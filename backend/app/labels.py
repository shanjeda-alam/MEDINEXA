"""Bangla labels for the fixed values used in directory replies."""

from unicodedata import normalize

SPECIALTY_BN = {
    "Medicine Specialist": "মেডিসিন বিশেষজ্ঞ",
    "Cardiologist": "হৃদরোগ বিশেষজ্ঞ",
    "Gynecologist": "গাইনি বিশেষজ্ঞ",
    "Obstetrician": "প্রসূতি বিশেষজ্ঞ",
    "Laparoscopic Surgeon": "ল্যাপারোস্কোপিক সার্জন",
}
PLACE_BN = {
    "Dhaka": "ঢাকা",
    "Chattogram": "চট্টগ্রাম",
    "Sylhet": "সিলেট",
    "Khulna": "খুলনা",
    "Rajshahi": "রাজশাহী",
    "Rangpur": "রংপুর",
    "Barishal": "বরিশাল",
    "Mymensingh": "ময়মনসিংহ",
    "Chapainawabganj": "চাঁপাইনবাবগঞ্জ",
    "Bagerhat": "বাগেরহাট",
    "Rajbari": "রাজবাড়ী",
    "Chuadanga": "চুয়াডাঙ্গা",
    "Jamalpur": "জামালপুর",
    "Faridpur": "ফরিদপুর",
    "Rangamati": "রাঙ্গামাটি",
    "Narayanganj": "নারায়ণগঞ্জ",
    "Sirajganj": "সিরাজগঞ্জ",
    "Satkhira": "সাতক্ষীরা",
    "Meherpur": "মেহেরপুর",
    "Thakurgaon": "ঠাকুরগাঁও",
    "Patuakhali": "পটুয়াখালী",
    "Lakshmipur": "লক্ষ্মীপুর",
    "Narail": "নড়াইল",
    "Bandarban": "বান্দরবান",
    "Moulvibazar": "মৌলভীবাজার",
    "Magura": "মাগুরা",
    "Brahmanbaria": "ব্রাহ্মণবাড়িয়া",
    "Kushtia": "কুষ্টিয়া",
    "Habiganj": "হবিগঞ্জ",
    "Nilphamari": "নীলফামারী",
    "Kurigram": "কুড়িগ্রাম",
    "Tangail": "টাঙ্গাইল",
    "Bogura": "বগুড়া",
    "Barguna": "বরগুনা",
    "Narsingdi": "নরসিংদী",
    "Natore": "নাটোর",
    "Dinajpur": "দিনাজপুর",
    "Manikganj": "মানিকগঞ্জ",
    "Munshiganj": "মুন্সীগঞ্জ",
    "Cumilla": "কুমিল্লা",
    "Jashore": "যশোর",
    "Pirojpur": "পিরোজপুর",
    "Kishoreganj": "কিশোরগঞ্জ",
    "Naogaon": "নওগাঁ",
    "Netrokona": "নেত্রকোণা",
    "Sunamganj": "সুনামগঞ্জ",
    "Bhola": "ভোলা",
    "Gaibandha": "গাইবান্ধা",
    "Panchagarh": "পঞ্চগড়",
    "Jhalokati": "ঝালকাঠি",
    "Cox's Bazar": "কক্সবাজার",
    "Chandpur": "চাঁদপুর",
    "Shariatpur": "শরীয়তপুর",
    "Gazipur": "গাজীপুর",
    "Khagrachhari": "খাগড়াছড়ি",
    "Lalmonirhat": "লালমনিরহাট",
    "Joypurhat": "জয়পুরহাট",
    "Pabna": "পাবনা",
    "Feni": "ফেনী",
    "Jhenaidah": "ঝিনাইদহ",
    "Madaripur": "মাদারীপুর",
    "Gopalganj": "গোপালগঞ্জ",
    "Noakhali": "নোয়াখালী",
    "Sherpur": "শেরপুর",
    "Uttara": "উত্তরা",
    "Gulshan": "গুলশান",
    "Khilgaon": "খিলগাঁও",
    "Badda": "বাড্ডা",
    "Mirpur": "মিরপুর",
    "Tejgaon": "তেজগাঁও",
    "Moghbazar": "মগবাজার",
    "Panthapath": "পান্থপথ",
    "Dhanmondi": "ধানমন্ডি",
    "Bakshibazar": "বকশীবাজার",
    "Kurmitola": "কুর্মিটোলা",
    "Sher-e-Bangla Nagar": "শেরেবাংলা নগর",
    "Mugda": "মুগদা",
    "Shahbagh": "শাহবাগ",
    "Agargaon": "আগারগাঁও",
    "Mitford": "মিটফোর্ড",
    "Mohakhali": "মহাখালী",
    "Chittagong": "চট্টগ্রাম",
}
HOSPITAL_TYPE_EN = {
    "সরকারি শিশু হাসপাতাল": "Government children's hospital",
    "সরকারি বিশেষায়িত হাসপাতাল": "Government specialised hospital",
    "সরকারি মেডিকেল বিশ্ববিদ্যালয় হাসপাতাল": "Government medical university hospital",
    "সরকারি মেডিকেল কলেজ হাসপাতাল": "Government medical college hospital",
    "সরকারি জেনারেল হাসপাতাল": "Government general hospital",
}

_TYPES = {normalize("NFC", k): v for k, v in HOSPITAL_TYPE_EN.items()}


def specialty(value: str, language: str) -> str:
    return SPECIALTY_BN.get(value, value) if language == "bn" else value


def place(value: str, language: str) -> str:
    return PLACE_BN.get(value, value) if language == "bn" else value


def hospital_type_english(value: str) -> str:
    return _TYPES.get(normalize("NFC", value), value)
