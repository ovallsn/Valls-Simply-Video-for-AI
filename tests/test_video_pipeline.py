import hashlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

from studio.analysis import Options, TextLine, add_frame, analyze, blank_screen, flag_disagreements
from studio.download import convert_to_mp4, video_link
from studio.export import ExportOptions, export
from studio.handoff import DEFAULT_GOALS, IMAGES, MAX_CAPTURES, BriefRequest, SavedPackage, prepare_handoff, select_captures
from studio.scrub import decode_block
from studio.media import AnalysisError, Cancelled, Runner, ffmpeg_tools, probe


def silent(*_):
    pass


class VideoLinkTest(unittest.TestCase):
    def test_video_links_and_invalid_hosts(self):
        for value in ("https://vm.tiktok.com/Example123/", "https://www.tiktok.com/@demo/video/123456789"):
            self.assertEqual(video_link(value).platform, "TikTok")
            self.assertEqual(video_link(value).url, value)
        for value in ("https://youtu.be/jNQXAC9IVRw?si=demo", "https://www.youtube.com/shorts/jNQXAC9IVRw",
                      "https://m.youtube.com/watch?v=jNQXAC9IVRw&list=example"):
            self.assertEqual(video_link(value).platform, "YouTube")
            self.assertEqual(video_link(value).url, "https://www.youtube.com/watch?v=jNQXAC9IVRw")
        for value in ("https://www.instagram.com/reel/Example123/?igsh=abc",
                      "https://instagram.com/p/Example123/", "https://www.instagram.com/share/reel/ABC123/"):
            self.assertEqual(video_link(value).platform, "Instagram")
        for value in ("https://www.facebook.com/share/r/Example123/", "https://facebook.com/reel/12345",
                      "https://m.facebook.com/watch/?v=123&ref=share", "https://fb.watch/Example123/",
                      "https://www.facebook.com/example/videos/123/"):
            self.assertEqual(video_link(value).platform, "Facebook")
        self.assertEqual(video_link("https://www.facebook.com/share/r/Example123/?mibextid=abc#video").url,
                         "https://www.facebook.com/share/r/Example123/")
        for value in ("https://facebook.com.evil.example/reel/123", "https://facebook.com/profile.php?id=123",
                      "https://www.facebook.com/share/r/", "https://facebook.com/watch/?v=bad",
                      "https://tiktok.com.evil.example/@demo/video/123", "https://vm.tiktok.com/",
                      "file:///tmp/video.mp4", "https://user@vm.tiktok.com/Example123/",
                      "https://www.youtube.com/playlist?list=123", "https://www.instagram.com/example/"):
            with self.assertRaises(AnalysisError):
                video_link(value)


class VideoPipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ffmpeg, cls.ffprobe = ffmpeg_tools()
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        cls.source = cls.root / "Vídeo de prueba ñ.mp4"
        subprocess.run([
            cls.ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=320x240:r=8:d=2",
            "-f", "lavfi", "-i", "color=blue:s=320x240:r=13:d=2",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[out]", "-map", "[out]",
            "-fps_mode", "vfr", "-c:v", "mpeg4", "-enc_time_base", "1:10000", str(cls.source),
        ], check=True, capture_output=True)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name)
        self.runner = Runner()
        self.video = probe(self.source, self.ffprobe, self.runner)

    def digest(self):
        return hashlib.sha256(self.source.read_bytes()).hexdigest()

    def test_download_fallback_produces_mp4(self):
        for codec in ("mpeg4", "ffv1"):
            with self.subTest(codec=codec):
                source = self.output / f"descarga-{codec}.mkv"
                subprocess.run([
                    self.ffmpeg, "-v", "error", "-i", str(self.source),
                    "-map", "0:v:0", "-fps_mode", "passthrough", "-c:v", codec, str(source),
                ], check=True, capture_output=True)
                original = probe(source, self.ffprobe, self.runner)
                converted = convert_to_mp4(original, self.ffmpeg, self.runner)
                result = probe(converted, self.ffprobe, self.runner)
                self.assertEqual(converted.suffix, ".mp4")
                self.assertEqual(result.display_size, original.display_size)
                self.assertAlmostEqual(result.duration, original.duration, delta=0.15)
                self.assertTrue(source.is_file())

    def test_french_ocr_and_localized_reports(self):
        source = self.output / "français.png"
        with Image.new("RGB", (1100, 300), "white") as image:
            ImageDraw.Draw(image).text((40, 90), "L’école française à Paris", fill="black",
                                       font=ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 74))
            image.save(source)
        video = self.output / "français.mp4"
        self.runner.run([self.ffmpeg, "-v", "error", "-loop", "1", "-i", str(source),
                         "-t", "1", "-c:v", "mpeg4", str(video)])
        draft = analyze(probe(video, self.ffprobe, self.runner), Options(transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual(draft.detected_language, "fra")
        self.assertIn("française", draft.frames[0].ocr)
        draft.frames[0].visual_note = "Nota original"
        for language, title in (("fr", "Analyse vidéo"), ("en", "Video analysis"), ("de", "Videoanalyse")):
            folder = export(draft, self.output, ExportOptions(language=language), self.runner, silent)
            with ZipFile(folder / "package.zip") as archive:
                summary = archive.read("summary.md").decode()
                self.assertTrue(summary.startswith("# " + title))
                self.assertIn("française", summary)
                self.assertIn("Nota original", summary)
                self.assertEqual(archive.read("summary.md"), (folder / "summary.md").read_bytes())
                self.assertEqual(archive.read("prompt_for_ai.md"), (folder / "prompt_for_ai.md").read_bytes())

    def test_native_vfr_timing_and_mode_selection(self):
        before = self.digest()
        quick = analyze(self.video, Options(ending=True), self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual([scene.start for scene in quick.scenes], [0, 2])
        self.assertEqual([f.role for f in quick.frames], ["start", "mid", "end"] * 2)
        self.assertEqual(quick.transcript_status, "El vídeo no tiene audio")
        fixed = analyze(self.video, Options(mode="fixed", interval=0.5), self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual(len(fixed.frames), 8)
        self.assertGreater(fixed.frames[5].time, 2.5)
        every = analyze(self.video, Options(mode="all"), self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual(len(every.frames), 42)
        self.assertAlmostEqual(every.frames[1].time, 1 / 8, places=5)
        self.assertAlmostEqual(every.frames[17].time - every.frames[16].time, 1 / 13, places=4)
        self.assertEqual(len(list((every.folder / "frames").glob("*.jpg"))), 42)
        self.assertEqual(self.digest(), before)

    def test_all_frames_in_both_packages_and_timed_evidence(self):
        draft = analyze(self.video, Options(mode="all", ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        draft.frames[3].ocr = "Texto de prueba"
        draft.frames[3].visual_note = "Comparación de pantallas"
        transcript = draft.folder / "transcript"
        transcript.mkdir()
        (transcript / "transcript.srt").write_text(
            "1\n00:00:00,375 --> 00:00:00,700\nFrase de prueba\n", encoding="utf-8")
        folder = export(draft, self.output, ExportOptions(), self.runner, silent)
        with ZipFile(folder / "package.zip") as archive:
            names = archive.namelist()
            self.assertEqual(len([n for n in names if n.startswith("frames/")]), len(draft.times))
            prompt = archive.read("prompt_for_ai.md").decode()
            row = next(line for line in prompt.splitlines() if "Frase de prueba" in line)
            self.assertIn(draft.frames[3].filename, row)
            self.assertIn("Texto de prueba", row)
            self.assertIn("Comparación de pantallas", row)
        folder = prepare_handoff(draft, self.output, self.runner, silent)
        with ZipFile(folder.with_suffix(".zip")) as archive:
            self.assertEqual(len([n for n in archive.namelist() if n.endswith(".jpg")]), len(draft.times))
            self.assertIn("Frase de prueba", archive.read("00_BRIEF.md").decode())

    def test_brief_keeps_user_goal_and_separates_evidence(self):
        from studio.analysis import Frame, SceneSummary, Draft, Options
        from studio.handoff import make_brief

        draft = Draft(self.output, self.video, Options(), [0., 1., 2.], [])
        first = Frame(0, 1, 0., "start", "Tab\nsite.example/path\nMenu", [
            TextLine("Tab", (0., 0., .2, .03), 95),
            TextLine("site.example/path", (0., .04, .2, .03), 95),
            TextLine("Menu", (0., .14, .2, .03), 95),
        ])
        last = Frame(2, 1, 2., "end", "Total 45", [TextLine("Total 45", (0., .5, .2, .1), 35, True)])
        entries = [(first, "01.jpg"), (last, "02.jpg")]
        draft.summaries = [SceneSummary(1, (0, 2), "Menu opens | review")]
        goal = "Explain just the navigation."
        brief = make_brief(draft, entries, BriefRequest("web", goal, language="en"))
        self.assertIn(goal, brief)
        self.assertNotIn("Build an original", brief)
        self.assertNotIn("site.example", brief)
        self.assertIn("Menu opens &#124; review", brief)
        self.assertIn("Total 45 [?]", brief)
        self.assertIn("01.jpg", next(row for row in brief.splitlines() if "Menu opens" in row))
        self.assertNotIn("Menu opens", make_brief(draft, entries[1:], BriefRequest()))
        transcript = draft.folder / "transcript"
        transcript.mkdir()
        (transcript / "transcript.srt").write_text(
            "1\n00:00:00,500 --> 00:00:01,500\nBetween images\n", encoding="utf-8")
        brief = make_brief(draft, entries, BriefRequest())
        row = next(row for row in brief.splitlines() if "Between images" in row)
        self.assertNotIn(".jpg", row)
        self.assertEqual(brief.count("Between images"), 1)
        self.assertIn("site.example/path", brief)

    def test_visual_gpu_selection_and_cpu_fallback(self):
        from unittest.mock import patch
        from studio.vision import run_model
        gpu = self.output / "vulkan"
        gpu.mkdir()
        (gpu / "model.exe").touch()
        args = [str(self.output / "model.exe"), "--mmproj", "projector.gguf"]
        listing = ("Vulkan0: Intel Iris (16000 MiB, 12000 MiB free)\n"
                   "Vulkan1: NVIDIA RTX (6000 MiB, 5000 MiB free)")
        with patch.object(self.runner, "run", side_effect=[listing, AnalysisError("VRAM"), "ok", "ok"]) as run:
            self.assertEqual(run_model(self.output, args, self.runner), "ok")
            self.assertIn("Vulkan1", run.call_args_list[1].args[0])
            self.assertEqual(run.call_args_list[2].args[0], args)
            self.assertEqual(self.runner.visual_backend, "CPU")
            self.assertEqual(run_model(self.output, args, self.runner), "ok")
            self.assertEqual(run.call_count, 4)

    def test_automatic_summary_covers_short_scenes_between_samples(self):
        opts = Options(mode="fixed", interval=5, ocr=False, transcript=False, automatic_summary=True)
        from unittest.mock import patch
        with patch("studio.vision_summary.summarize"):
            draft = analyze(self.video, opts, self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual({frame.scene for frame in draft.frames}, {1, 2})
        self.assertEqual({frame.scene for frame in select_captures(draft, self.runner)}, {1, 2})

    def test_automatic_summary_respects_audio_and_frame_exclusions(self):
        from studio.analysis import SceneSummary
        from studio.vision_summary import groups
        draft = analyze(self.video, Options(mode="fixed", interval=0.5, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        batches = groups(draft.frames)
        self.assertTrue(all(len({frame.scene for frame in batch}) == 1 for batch in batches))
        draft.summaries = [SceneSummary(batch[0].scene, tuple(f.index for f in batch), f"Section {i}")
                           for i, batch in enumerate(batches)]
        draft.overview = "PRIVATE_AUDIO_SUMMARY"
        draft.overview_uses_audio = True
        transcript = draft.folder / "transcript"
        transcript.mkdir()
        (transcript / "transcript.srt").write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nSpeech\n", encoding="utf-8")
        folder = export(draft, self.output, ExportOptions(transcript=False), self.runner, silent)
        with ZipFile(folder / "package.zip") as archive:
            for name in ("summary.md", "prompt_for_ai.md", "analysis.json"):
                self.assertNotIn(b"PRIVATE_AUDIO_SUMMARY", archive.read(name))
                self.assertIn(b"Section 0", archive.read(name))
        draft.excluded_frames.add(draft.frames[0].index)
        folder = prepare_handoff(draft, self.output, self.runner, silent)
        with ZipFile(folder.with_suffix(".zip")) as archive:
            brief = archive.read("00_BRIEF.md")
            self.assertNotIn(b"PRIVATE_AUDIO_SUMMARY", brief)
            self.assertNotIn(b"Section 0", brief)
            self.assertIn(b"Section 1", brief)
            self.assertNotIn("summary.md", archive.namelist())

    def test_custom_resolution_count_and_zip_limit(self):
        opts = Options(mode="fixed", sample_count=9, max_edge=160, zip_limit=3, ocr=False, transcript=False)
        draft = analyze(self.video, opts, self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual(len(draft.frames), 9)
        self.assertEqual(len({frame.index for frame in draft.frames}), 9)
        self.assertEqual(draft.frames[-1].index, len(draft.times) - 1)
        with Image.open(draft.image(draft.frames[0])) as image:
            self.assertEqual(image.size, (160, 120))
        draft.frames[0].visual_suggestion = "Unconfirmed description"
        draft.frames[0].visual_note = "Confirmed description"
        folder = prepare_handoff(draft, self.output, self.runner, silent)
        with ZipFile(folder.with_suffix(".zip")) as archive:
            self.assertLessEqual(sum(name.endswith(".jpg") for name in archive.namelist()), 3)
            self.assertNotIn(b"Unconfirmed description", archive.read("00_BRIEF.md"))
            self.assertIn(b"Confirmed description", archive.read("00_BRIEF.md"))
        draft.zip_selection = {frame.index for frame in draft.frames}
        self.assertEqual(len(select_captures(draft, self.runner)), 9)
        draft.zip_selection = None
        draft.options = Options(mode="fixed", zip_limit=1)
        self.assertEqual(len(select_captures(draft, self.runner)), 1)

    def test_screen_changes_and_manual_exclusions(self):
        draft = analyze(self.video, Options(mode="all", ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        draft.options = Options(mode="fixed", ocr=False, transcript=False)
        for i, frame in enumerate(draft.frames):
            with Image.new("RGB", (90, 160), "white") as image:
                draw = ImageDraw.Draw(image)
                draw.rectangle((0, 0, 89, 79), fill=("red", "green", "blue", "yellow")[i // 12])
                draw.rectangle((0, 80, 89, 159), fill="white" if i % 2 else "black")
                image.save(draft.image(frame))
        selected = select_captures(draft, self.runner)
        self.assertLessEqual(len(selected), MAX_CAPTURES)
        self.assertEqual({frame.index // 12 for frame in selected}, {0, 1, 2, 3})
        draft.zip_selection = {0, 12, 24}
        draft.excluded_frames.add(12)
        self.assertEqual([frame.index for frame in select_captures(draft, self.runner)], [0, 24])

    def test_short_screen_change_between_samples(self):
        clip = self.output / "assembly.mp4"
        # A mounting indicator appears briefly while the rest of the picture stays still.
        subprocess.run([self.ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=gray:s=640x360:r=20:d=3",
                        "-vf", "drawbox=x=280:y=120:w=48:h=34:color=white:t=fill:enable='between(t,0.6,1.3)'",
                        "-c:v", "mpeg4", str(clip)], check=True)
        video = probe(clip, self.ffprobe, self.runner)
        draft = analyze(video, Options(mode="fixed", interval=2, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual(len(draft.scenes), 1)
        self.assertIn((11, 12), draft.changes)
        selected = select_captures(draft, self.runner)
        self.assertTrue({11, 12}.issubset({frame.index for frame in selected}))
        self.assertLessEqual(len(selected), MAX_CAPTURES)
        exact = analyze(video, Options(mode="fixed", sample_count=2, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual(len(exact.frames), 2)

    def test_review_and_reuse_without_video(self):
        from studio.analysis import SceneSummary, model_disagreements
        from studio.handoff import reopen_package, copy_message
        draft = analyze(self.video, Options(mode="fixed", interval=1, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        frame = draft.frames[0]
        frame.ocr = "12,35 €"
        frame.text_lines = [TextLine(frame.ocr, (.1, .2, .15, .02), 91)]
        draft.summaries = [SceneSummary(1, (frame.index,), "The price is 12,85 €")]
        model_disagreements(draft)
        self.assertTrue(frame.needs_review)
        folder = prepare_handoff(draft, self.output, self.runner, silent, BriefRequest("explain", "Old goal"))
        self.assertIn("[?]", (folder / "00_BRIEF.md").read_text("utf8"))
        self.assertEqual(draft.saved_indices, frozenset(f.index for f in select_captures(draft, self.runner)))
        frame.correct_text("12,85 €")
        self.assertEqual(frame.ocr, "12,85 €")
        request = BriefRequest("web", "New goal", language="en")
        reused = reopen_package(folder, self.output, request, self.runner, silent)
        self.assertNotEqual(folder, reused)
        self.assertIn("New goal", copy_message(request))
        brief = (reused / "00_BRIEF.md").read_text("utf8")
        self.assertIn("New goal", brief)
        self.assertNotIn("Old goal", brief)
        self.assertIn("12,35", brief)
        with ZipFile(folder.with_suffix(".zip")) as original, ZipFile(reused.with_suffix(".zip")) as new:
            self.assertEqual(original.namelist(), new.namelist())
            for name in new.namelist()[1:]:
                self.assertEqual(original.read(name), new.read(name))
        (folder / IMAGES / "extra.jpg").touch()
        with self.assertRaises(AnalysisError):
            reopen_package(folder, self.output, request, self.runner, silent)

    def test_conflicting_decimal_readings_are_flagged(self):
        draft = analyze(self.video, Options(mode="fixed", interval=0.5, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        for frame, value in zip(draft.frames, ("12,35 €", "12,85 €", "12,85 €")):
            frame.text_lines = [TextLine(value, (.1, .2, .15, .02), 91)]
        flag_disagreements(draft.frames)
        self.assertTrue(draft.frames[0].text_lines[0].uncertain)
        self.assertTrue(draft.frames[1].text_lines[0].uncertain)
        self.assertFalse(draft.frames[2].text_lines[0].uncertain)

    def test_vfr_preview_and_manual_zip_selection(self):
        draft = analyze(self.video, Options(mode="fixed", interval=0.5, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        images = decode_block(draft, 15, self.runner, 3)
        self.assertEqual(len(images), 3)
        with Image.open(io.BytesIO(images[0])) as red, Image.open(io.BytesIO(images[1])) as blue:
            self.assertGreater(red.getpixel((0, 0))[0], 200)
            self.assertGreater(blue.getpixel((0, 0))[2], 200)
        for index in range(10, 21):
            frame = add_frame(draft, draft.times[index], self.ffmpeg, self.runner, silent)
            self.assertEqual(frame.index, index)
            draft.pinned_frames.add(index)
        draft.excluded_frames.add(14)
        folder = prepare_handoff(draft, self.output, self.runner, silent)
        with ZipFile(folder.with_suffix(".zip")) as archive:
            jpgs = [name for name in archive.namelist() if name.endswith(".jpg")]
            self.assertEqual(len(jpgs), 10)
            for frame in draft.frames:
                if frame.index in draft.pinned_frames and frame.index != 14:
                    self.assertIn(draft.image(frame).read_bytes(), [archive.read(name) for name in jpgs])

    def test_live_zip_edit_and_failed_replace(self):
        from unittest.mock import patch

        draft = analyze(self.video, Options(mode="fixed", interval=0.5, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        folder = prepare_handoff(draft, self.output, self.runner, silent)
        draft.zip_selection = {draft.frames[0].index, draft.frames[-1].index}
        saved = SavedPackage.record(folder)
        before = {f: f.read_bytes() for f in folder.rglob("*") if f.is_file()}
        before[saved.archive] = saved.archive.read_bytes()
        with patch("studio.handoff.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                prepare_handoff(draft, self.output, self.runner, silent, previous=saved)
        self.assertEqual(before, {f: f.read_bytes() for f in before})
        updated = prepare_handoff(draft, self.output, self.runner, silent, previous=saved)
        self.assertEqual(folder, updated)
        with ZipFile(folder.with_suffix(".zip")) as archive:
            jpgs = [name for name in archive.namelist() if name.endswith(".jpg")]
            self.assertEqual(len(jpgs), 2)
            self.assertEqual(set(archive.namelist()), {f.relative_to(folder).as_posix()
                                                      for f in folder.rglob("*") if f.is_file()})
            for name in jpgs:
                self.assertIn(name, archive.read("00_BRIEF.md").decode())
        saved = SavedPackage.record(folder)
        extra = folder / IMAGES / "private.txt"
        extra.write_text("Personal", encoding="utf-8")
        with self.assertRaises(AnalysisError):
            prepare_handoff(draft, self.output, self.runner, silent, previous=saved)
        self.assertEqual(extra.read_text(encoding="utf-8"), "Personal")
        extra.unlink()
        (folder / "00_BRIEF.md").write_text("Edited", encoding="utf-8")
        with self.assertRaises(AnalysisError):
            prepare_handoff(draft, self.output, self.runner, silent, previous=saved)
        self.assertEqual((folder / "00_BRIEF.md").read_text(encoding="utf-8"), "Edited")

    def test_rotation_extra_frame_and_zip_privacy(self):
        rotated_path = self.output / "Toma girada.mp4"
        subprocess.run([
            self.ffmpeg, "-v", "error", "-display_rotation", "90", "-i", str(self.source),
            "-map", "0:v:0", "-c", "copy", str(rotated_path),
        ], check=True, capture_output=True)
        rotated = probe(rotated_path, self.ffprobe, self.runner)
        self.assertEqual(rotated.display_size, (240, 320))
        draft = analyze(rotated, Options(full=True, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        frame = add_frame(draft, 0.63, self.ffmpeg, self.runner, silent)
        self.assertEqual(frame.time, 0.625)
        frame.visual_note = "Pantalla roja de prueba."
        with Image.open(draft.image(frame, full=True)) as image:
            self.assertEqual(image.size, (240, 320))
        transcript = draft.folder / "transcript"
        transcript.mkdir()
        (transcript / "transcript.srt").write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nPRIVATE_FIXTURE\n", encoding="utf-8",
        )
        draft.transcript_status = "Completada"
        first = export(draft, self.output, ExportOptions(transcript=False, frames=False), self.runner, silent)
        second = export(draft, self.output, ExportOptions(full=True), self.runner, silent)
        self.assertNotEqual(first, second)
        self.assertIn("PRIVATE_FIXTURE", (first / "summary.md").read_text(encoding="utf-8"))
        with ZipFile(first / "package.zip") as package:
            names = package.namelist()
            self.assertFalse(any(name.startswith(("frames/", "frames_full/", "transcript/")) for name in names))
            self.assertTrue(any(name.startswith("storyboard/") for name in names))
            self.assertNotIn(b"PRIVATE_FIXTURE", package.read("summary.md"))
            self.assertNotIn(b"PRIVATE_FIXTURE", package.read("prompt_for_ai.md"))
            data = json.loads(package.read("analysis.json"))
            self.assertEqual(data["transcript"], [])
            self.assertTrue(all(item["image"] is None and item["full_image"] is None for item in data["frames"]))
            card_path = data["frames"][0]["card"]
            self.assertIn(card_path, names)
            self.assertEqual(data["frames"][1]["visual_note"], frame.visual_note)
            with Image.open(io.BytesIO(package.read(card_path))) as card:
                private_height = card.height
        with ZipFile(second / "package.zip") as package:
            data = json.loads(package.read("analysis.json"))
            self.assertEqual(data["transcript"][0]["text"], "PRIVATE_FIXTURE")
            self.assertIn(data["frames"][0]["full_image"], package.namelist())
            with Image.open(io.BytesIO(package.read(data["frames"][0]["card"]))) as card:
                self.assertGreater(card.height, private_height)

    def test_cancel_cleans_draft_and_preserves_source(self):
        before = self.digest()

        def interrupt(progress, _):
            if progress >= 35:
                self.runner.cancel()

        with self.assertRaises(Cancelled):
            analyze(self.video, Options(mode="all"), self.output, self.ffmpeg, self.runner, interrupt)
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertEqual(self.digest(), before)

    def test_real_ocr_and_transcription_with_bundled_assets(self):
        image_path = self.output / "text.png"
        audio_path = self.output / "speech.wav"
        video_path = self.output / "Texto y voz.mp4"
        with Image.new("RGB", (800, 450), "white") as image:
            ImageDraw.Draw(image).text((55, 165), "VALLS VIDEO", fill="black", font=ImageFont.load_default(78))
            image.save(image_path)
        script = (
            "Add-Type -AssemblyName System.Speech;"
            "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            f"$voice.SetOutputToWaveFile('{str(audio_path).replace(chr(39), chr(39) * 2)}');"
            "$voice.Speak('This is a local video test. Please read the text on the screen.');"
            "$voice.Dispose()"
        )
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                       check=True, capture_output=True)
        subprocess.run([
            self.ffmpeg, "-v", "error", "-loop", "1", "-framerate", "5", "-i", str(image_path),
            "-i", str(audio_path), "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(video_path),
        ], check=True, capture_output=True)
        video = probe(video_path, self.ffprobe, self.runner)
        draft = analyze(video, Options(audio_language="en"), self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual(draft.ocr_status, "Completado")
        self.assertIn("VALLS VIDEO", " ".join(frame.ocr for frame in draft.frames))
        lines = [line for frame in draft.frames for line in frame.text_lines if "VALLS VIDEO" in line.text]
        self.assertTrue(lines)
        self.assertTrue(all(0 <= value <= 1 for value in lines[0].box))
        self.assertEqual(draft.transcript_status, "Completada")
        captions = (draft.folder / "transcript" / "transcript.srt").read_text(encoding="utf-8")
        self.assertIn("video test", captions.lower())
        reference = prepare_handoff(
            draft, self.output, self.runner, silent,
            BriefRequest("build", "Reproduce los pasos del ejemplo."),
        )
        brief = (reference / "00_BRIEF.md").read_text(encoding="utf-8")
        self.assertIn("Reproduce los pasos del ejemplo.", brief)
        self.assertIn("especificación", brief)
        self.assertIn("## Audio del vídeo", brief)
        self.assertIn("video test", brief.lower())
        with ZipFile(reference.with_suffix(".zip")) as archive:
            self.assertIsNone(archive.testzip())
            self.assertNotIn("transcript.txt", archive.namelist())
            self.assertNotIn("transcript.srt", archive.namelist())
            self.assertIn("video test", archive.read("00_BRIEF.md").decode().lower())
            self.assertEqual(archive.read("00_BRIEF.md"), (reference / "00_BRIEF.md").read_bytes())
        web = prepare_handoff(draft, self.output, self.runner, silent, BriefRequest("web"))
        web_brief = (web / "00_BRIEF.md").read_text(encoding="utf-8")
        self.assertIn("HTML, CSS y JavaScript", web_brief)
        self.assertIn(DEFAULT_GOALS["web"], web_brief)
        self.assertNotIn("## Audio del vídeo", web_brief)
        with ZipFile(web.with_suffix(".zip")) as archive:
            self.assertNotIn("transcript.txt", archive.namelist())
            self.assertNotIn("transcript.srt", archive.namelist())

    def test_web_mode_preserves_changed_screens_and_crops_header(self):
        draft = analyze(self.video, Options(mode="web", interval=0.5, web_crop=10, ocr=False),
                        self.output, self.ffmpeg, self.runner, silent)
        self.assertEqual([frame.time for frame in draft.frames], [0, 2])
        self.assertGreater(draft.removed_similar, 0)
        with Image.open(draft.image(draft.frames[0])) as image:
            self.assertEqual(image.size, (320, 216))
        result = export(draft, self.output, ExportOptions(zip=False), self.runner, silent)
        data = json.loads((result / "analysis.json").read_text(encoding="utf-8"))
        self.assertEqual(data["sampling"]["crop_top_percent"], 10)
        self.assertIn("Revisar el diseño web", (result / "prompt_for_ai.md").read_text(encoding="utf-8"))
        draft.excluded_frames.add(draft.frames[0].index)
        result = export(draft, self.output, ExportOptions(), self.runner, silent)
        data = json.loads((result / "analysis.json").read_text(encoding="utf-8"))
        self.assertEqual([frame["time_seconds"] for frame in data["frames"]], [2])
        self.assertEqual(len(list((result / "fichas").glob("*.jpg"))), 1)

    def test_loading_filter_ignores_browser_header_but_keeps_a_visible_title(self):
        for color in ("white", "#333e50"):
            with Image.new("RGB", (1084, 576), color) as image:
                draw = ImageDraw.Draw(image)
                draw.rectangle((0, 0, 1083, 66), fill="#101f2b")
                draw.rectangle((540, 246, 545, 251), fill="black")
                self.assertTrue(blank_screen(image, False))
                draw.text((285, 210), "Contenido de la página", fill="#202000" if color == "white" else "white",
                          font=ImageFont.load_default(48))
                self.assertFalse(blank_screen(image, False))

    def test_compact_handoff_writes_brief_captures_and_zip(self):
        draft = analyze(self.video, Options(mode="fixed", interval=0.5, ocr=False, transcript=False),
                        self.output, self.ffmpeg, self.runner, silent)
        extra = add_frame(draft, 0.125, self.ffmpeg, self.runner, silent)
        extra.visual_note = "Nota de muestra | comprueba la imagen."
        draft.excluded_frames.add(draft.frames[-1].index)
        for time in (0.25, 0.375, 0.625):
            add_frame(draft, time, self.ffmpeg, self.runner, silent)
        folder = prepare_handoff(draft, self.output, self.runner, silent)
        shots = sorted((folder / IMAGES).glob("*.jpg"))
        self.assertEqual({f.name for f in folder.iterdir()}, {"00_BRIEF.md", IMAGES})
        self.assertTrue(1 <= len(shots) <= MAX_CAPTURES)
        self.assertTrue(any("00-00-00.125" in file.name for file in shots))
        self.assertFalse(any("00-00-03.538" in file.name for file in shots))
        brief = (folder / "00_BRIEF.md").read_text(encoding="utf-8")
        self.assertIn("Nota de muestra &#124; comprueba la imagen.", brief)
        self.assertIn(DEFAULT_GOALS["explain"], brief)
        self.assertIn("enumera los pasos en orden", brief)
        self.assertNotIn("HTML, CSS", brief)
        self.assertTrue(all(file.name in brief for file in shots))
        with ZipFile(folder.with_suffix(".zip")) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {"00_BRIEF.md", *(f"{IMAGES}/{file.name}" for file in shots)})
            for file in shots:
                self.assertEqual(archive.read(f"{IMAGES}/{file.name}"), file.read_bytes())


if __name__ == "__main__":
    unittest.main()
