"""Native names for the language pickers. Codes follow Whisper and Tesseract."""
LANGUAGES = {
    "es": "Español", "en": "English", "fr": "Français", "pt": "Português",
    "it": "Italiano", "de": "Deutsch", "ca": "Català", "nl": "Nederlands",
    "pl": "Polski", "tr": "Türkçe", "ru": "Русский", "uk": "Українська",
    "zh": "简体中文", "ja": "日本語", "ko": "한국어", "hi": "हिन्दी",
    "id": "Bahasa Indonesia", "vi": "Tiếng Việt",
}

OCR_LANGUAGES = {
    "spa": "Español", "eng": "English", "fra": "Français", "por": "Português",
    "ita": "Italiano", "deu": "Deutsch", "cat": "Català", "nld": "Nederlands",
    "pol": "Polski", "tur": "Türkçe", "rus": "Русский", "ukr": "Українська",
    "chi_sim": "简体中文", "chi_tra": "繁體中文", "jpn": "日本語", "kor": "한국어",
    "hin": "हिन्दी", "ind": "Bahasa Indonesia", "vie": "Tiếng Việt",
    "ara": "العربية", "ben": "বাংলা", "tha": "ไทย",
}
DEFAULT_OCR = "fra+spa+eng"

AUDIO_LANGUAGES = {
    **LANGUAGES, "ar": "العربية", "bn": "বাংলা", "th": "ไทย", "af": "Afrikaans",
    "am": "አማርኛ", "as": "অসমীয়া", "az": "Azərbaycanca", "ba": "Башҡортса",
    "be": "Беларуская", "bg": "Български", "bo": "བོད་ཡིག", "br": "Brezhoneg",
    "bs": "Bosanski", "cs": "Čeština", "cy": "Cymraeg", "da": "Dansk",
    "el": "Ελληνικά", "et": "Eesti", "eu": "Euskara", "fa": "فارسی",
    "fi": "Suomi", "fo": "Føroyskt", "gl": "Galego", "gu": "ગુજરાતી",
    "ha": "Hausa", "haw": "ʻŌlelo Hawaiʻi", "he": "עברית", "hr": "Hrvatski",
    "ht": "Kreyòl ayisyen", "hu": "Magyar", "hy": "Հայերեն", "is": "Íslenska",
    "jw": "Basa Jawa", "ka": "ქართული", "kk": "Қазақша", "km": "ខ្មែរ",
    "kn": "ಕನ್ನಡ", "la": "Latina", "lb": "Lëtzebuergesch", "ln": "Lingála",
    "lo": "ລາວ", "lt": "Lietuvių", "lv": "Latviešu", "mg": "Malagasy",
    "mi": "Māori", "mk": "Македонски", "ml": "മലയാളം", "mn": "Монгол",
    "mr": "मराठी", "ms": "Bahasa Melayu", "mt": "Malti", "my": "မြန်မာ",
    "ne": "नेपाली", "nn": "Nynorsk", "no": "Norsk", "oc": "Occitan",
    "pa": "ਪੰਜਾਬੀ", "ps": "پښتو", "ro": "Română", "sa": "संस्कृतम्",
    "sd": "سنڌي", "si": "සිංහල", "sk": "Slovenčina", "sl": "Slovenščina",
    "sn": "Shona", "so": "Soomaali", "sq": "Shqip", "sr": "Српски",
    "su": "Basa Sunda", "sv": "Svenska", "sw": "Kiswahili", "ta": "தமிழ்",
    "te": "తెలుగు", "tg": "Тоҷикӣ", "tk": "Türkmençe", "tl": "Tagalog",
    "tt": "Татарча", "ur": "اردو", "uz": "O‘zbekcha", "yi": "ייִדיש",
    "yo": "Yorùbá",
}

