from concurrent.futures import ThreadPoolExecutor

from cliente import get_client

# Nombres en inglés: es como los espera SalamandraTA en el prompt
IDIOMES = {
    "ar": "Arabic",
    "an": "Aragonese",
    "ast": "Asturian",
    "eu": "Basque",
    "bg": "Bulgarian",
    "ca": "Catalan",
    "ca-valencia": "Valencian",
    "zh": "Chinese",
    "hr": "Croatian",
    "cs": "Czech",
    "da": "Danish",
    "nl": "Dutch",
    "en": "English",
    "et": "Estonian",
    "fi": "Finnish",
    "fr": "French",
    "gl": "Galician",
    "de": "German",
    "el": "Greek",
    "hi": "Hindi",
    "hu": "Hungarian",
    "ga": "Irish",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "lv": "Latvian",
    "lt": "Lithuanian",
    "mt": "Maltese",
    "nb": "Norwegian Bokmål",
    "nn": "Norwegian Nynorsk",
    "oc": "Occitan",
    "oc-aranes": "Aranese",
    "pl": "Polish",
    "pt": "Portuguese",
    "ro": "Romanian",
    "ru": "Russian",
    "sr": "Serbian",
    "sk": "Slovak",
    "sl": "Slovenian",
    "es": "Spanish",
    "sv": "Swedish",
    "uk": "Ukrainian",
    "cy": "Welsh",
}

# Nombres en catalán, para pedir a ALIA que responda en ese idioma
NOMS_IDIOMA = {
    "ar": "àrab",
    "an": "aragonès",
    "ast": "asturià",
    "eu": "basc",
    "bg": "búlgar",
    "ca": "català",
    "ca-valencia": "valencià",
    "zh": "xinès simplificat",
    "hr": "croat",
    "cs": "txec",
    "da": "danès",
    "nl": "neerlandès",
    "en": "anglès",
    "et": "estonià",
    "fi": "finès",
    "fr": "francès",
    "gl": "gallec",
    "de": "alemany",
    "el": "grec",
    "hi": "hindi",
    "hu": "hongarès",
    "ga": "irlandès",
    "it": "italià",
    "ja": "japonès",
    "ko": "coreà",
    "lv": "letó",
    "lt": "lituà",
    "mt": "maltès",
    "nb": "noruec (bokmål)",
    "nn": "noruec (nynorsk)",
    "oc": "occità",
    "oc-aranes": "aranès",
    "pl": "polonès",
    "pt": "portuguès",
    "ro": "romanès",
    "ru": "rus",
    "sr": "serbi",
    "sk": "eslovac",
    "sl": "eslovè",
    "es": "castellà",
    "sv": "suec",
    "uk": "ucraïnès",
    "cy": "gal·lès",
}


def tradueix(text: str, desti: str, origen: str = "ca") -> str:
    o, d = IDIOMES[origen], IDIOMES[desti]
    r = get_client().chat.completions.create(
        model="salamandra-ta-7b",
        messages=[
            {"role": "system", "content": ""},
            # Formato exacto que exige SalamandraTA, espacios incluidos
            {"role": "user", "content": f"Translate the following text from {o} into {d}.\n{o}: {text} \n{d}: "},
        ],
        temperature=0.0,
        max_tokens=1024,
    )
    return r.choices[0].message.content.strip()


def tradueix_transcripcio(transcripcio: dict, desti: str, max_paralel: int = 8) -> list[dict]:
    segs = transcripcio["segments"]
    with ThreadPoolExecutor(max_workers=max_paralel) as pool:
        traduccions = list(pool.map(lambda s: tradueix(s["text"], desti), segs))
    return [{"id": s["id"], "start": s["start"], "end": s["end"], "text": t} for s, t in zip(segs, traduccions)]
