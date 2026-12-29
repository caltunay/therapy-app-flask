"""The words of Zıt Kelimeler. The rules for them are in docs/agents/opposites.md."""
from typing import NamedTuple


class Pair(NamedTuple):
    word: str            # what the patient sees and hears
    opposite: str        # the expected answer
    accepted: list       # other right answers when the patient says or types it
    unrelated: str       # the wrong choice at the first level
    related: list        # the three wrong choices at the second level


_PAIRS = [
    # What things are like
    Pair('sıcak', 'soğuk', [], 'masa', ['ılık', 'güneş', 'kalın']),
    Pair('büyük', 'küçük', ['ufak', 'minik'], 'tabak', ['orta', 'geniş', 'ağır']),
    Pair('uzun', 'kısa', [], 'çorba', ['ince', 'yüksek', 'geniş']),
    Pair('yeni', 'eski', [], 'bulut', ['temiz', 'modern', 'pahalı']),
    Pair('güzel', 'çirkin', ['kötü'], 'kaşık', ['hoş', 'süslü', 'renkli']),
    Pair('iyi', 'kötü', ['fena'], 'halı', ['hoş', 'sakin', 'doğru']),
    Pair('temiz', 'kirli', ['pis'], 'ağaç', ['parlak', 'sabun', 'düzenli']),
    Pair('açık', 'kapalı', ['koyu'], 'muz', ['pencere', 'geniş', 'parlak']),
    Pair('dolu', 'boş', [], 'köpek', ['bardak', 'ağır', 'kalabalık']),
    Pair('ağır', 'hafif', [], 'perde', ['büyük', 'taş', 'kalın']),
    Pair('hızlı', 'yavaş', ['ağır'], 'limon', ['acele', 'araba', 'çabuk']),
    Pair('zor', 'kolay', ['basit'], 'çiçek', ['karışık', 'yorucu', 'uzun']),
    Pair('pahalı', 'ucuz', ['hesaplı', 'uygun'], 'yağmur', ['değerli', 'para', 'kaliteli']),
    Pair('kalın', 'ince', [], 'balık', ['geniş', 'ağır', 'uzun']),
    Pair('geniş', 'dar', [], 'peynir', ['uzun', 'büyük', 'bol']),
    Pair('ıslak', 'kuru', [], 'defter', ['yağmur', 'nemli', 'soğuk']),
    Pair('sert', 'yumuşak', [], 'saat', ['taş', 'kalın', 'keskin']),
    Pair('karanlık', 'aydınlık', ['ışıklı'], 'ekmek', ['gece', 'siyah', 'sessiz']),
    Pair('siyah', 'beyaz', ['ak'], 'çanta', ['gri', 'koyu', 'kırmızı']),
    Pair('uzak', 'yakın', [], 'çorap', ['yol', 'yabancı', 'yüksek']),
    Pair('yüksek', 'alçak', ['düşük', 'kısık'], 'çay', ['dağ', 'uzun', 'büyük']),
    Pair('doğru', 'yanlış', ['hatalı', 'yalan', 'eğri'], 'şemsiye', ['gerçek', 'iyi', 'kolay']),
    Pair('aynı', 'farklı', ['başka', 'değişik', 'ayrı'], 'çaydanlık', ['benzer', 'eşit', 'tek']),
    Pair('gürültülü', 'sessiz', ['sakin', 'gürültüsüz'], 'sabun', ['kalabalık', 'müzik', 'hızlı']),
    Pair('kalabalık', 'tenha', ['boş', 'ıssız', 'sakin'], 'yumurta', ['gürültülü', 'şehir', 'insan']),

    # Food
    Pair('tatlı', 'acı', ['ekşi', 'tuzlu'], 'çekiç', ['bal', 'şeker', 'lezzetli']),
    Pair('taze', 'bayat', ['kuru'], 'anahtar', ['ekmek', 'sıcak', 'lezzetli']),
    Pair('çiğ', 'pişmiş', [], 'ayakkabı', ['et', 'taze', 'sebze']),

    # People
    Pair('genç', 'yaşlı', ['ihtiyar'], 'kapı', ['çocuk', 'delikanlı', 'güzel']),
    Pair('zengin', 'fakir', ['yoksul'], 'terlik', ['cömert', 'para', 'ünlü']),
    Pair('mutlu', 'mutsuz', ['üzgün', 'üzüntülü', 'kederli'], 'kalem', ['neşeli', 'sakin', 'şanslı']),
    Pair('güçlü', 'güçsüz', ['zayıf', 'kuvvetsiz'], 'pencere', ['cesur', 'kaslı', 'büyük']),
    Pair('zayıf', 'şişman', ['kilolu', 'tombul', 'güçlü', 'kuvvetli'], 'kitap', ['uzun', 'ince', 'narin']),
    Pair('tembel', 'çalışkan', [], 'tencere', ['yorgun', 'uykulu', 'yavaş']),
    Pair('cesur', 'korkak', ['ürkek', 'ödlek'], 'havlu', ['güçlü', 'kahraman', 'akıllı']),
    Pair('sinirli', 'sakin', ['rahat'], 'battaniye', ['üzgün', 'yorgun', 'heyecanlı']),
    Pair('tok', 'aç', [], 'köprü', ['yemek', 'dolu', 'susuz']),
    Pair('hasta', 'sağlıklı', ['iyi', 'sağlam'], 'bisiklet', ['yorgun', 'ilaç', 'üzgün']),
    Pair('kadın', 'erkek', ['adam'], 'dolap', ['anne', 'çocuk', 'teyze']),
    Pair('dost', 'düşman', [], 'kova', ['komşu', 'kardeş', 'misafir']),

    # Time and place
    Pair('gece', 'gündüz', [], 'makas', ['akşam', 'ay', 'uyku']),
    Pair('sabah', 'akşam', [], 'tarak', ['kahvaltı', 'öğle', 'güneş']),
    Pair('yaz', 'kış', [], 'çatal', ['deniz', 'sıcak', 'bahar']),
    Pair('önce', 'sonra', [], 'halı', ['şimdi', 'dün', 'erken']),
    Pair('ilk', 'son', ['sonuncu'], 'battaniye', ['birinci', 'orta', 'yeni']),
    Pair('aşağı', 'yukarı', [], 'elma', ['merdiven', 'yan', 'asansör']),
    Pair('ileri', 'geri', [], 'çilek', ['yan', 'hızlı', 'yol']),
    Pair('sağ', 'sol', [], 'gömlek', ['el', 'düz', 'yukarı']),
    Pair('ön', 'arka', [], 'portakal', ['kapı', 'yan', 'üst']),
    Pair('üst', 'alt', [], 'kedi', ['yan', 'orta', 'çatı']),
    Pair('içeri', 'dışarı', [], 'patates', ['ev', 'oda', 'yukarı']),
    Pair('kuzey', 'güney', [], 'çikolata', ['doğu', 'batı', 'yön']),

    # Small words
    Pair('var', 'yok', [], 'şapka', ['çok', 'dolu', 'tamam']),
    Pair('evet', 'hayır', [], 'tavuk', ['belki', 'tamam', 'lütfen']),
    Pair('çok', 'az', [], 'radyo', ['büyük', 'dolu', 'fazla']),
    Pair('soru', 'cevap', ['yanıt'], 'kazak', ['sınav', 'kelime', 'konuşma']),

    # Things people do
    Pair('gelmek', 'gitmek', [], 'yazmak', ['yürümek', 'beklemek', 'bakmak']),
    Pair('girmek', 'çıkmak', [], 'pişirmek', ['açmak', 'yürümek', 'beklemek']),
    Pair('açmak', 'kapatmak', ['kapamak'], 'yüzmek', ['girmek', 'çalmak', 'itmek']),
    Pair('almak', 'vermek', ['satmak'], 'uyumak', ['istemek', 'taşımak', 'tutmak']),
    Pair('oturmak', 'kalkmak', ['ayağa kalkmak', 'ayakta durmak'], 'içmek', ['yatmak', 'dinlenmek', 'yaslanmak']),
    Pair('uyumak', 'uyanmak', ['kalkmak'], 'süpürmek', ['yatmak', 'dinlenmek', 'esnemek']),
    Pair('gülmek', 'ağlamak', [], 'yıkamak', ['sevinmek', 'konuşmak', 'eğlenmek']),
    Pair('binmek', 'inmek', [], 'okumak', ['gitmek', 'sürmek', 'beklemek']),
    Pair('hatırlamak', 'unutmak', [], 'yüzmek', ['düşünmek', 'bilmek', 'öğrenmek']),
    Pair('başlamak', 'bitirmek', ['bitmek', 'tamamlamak', 'durmak', 'sona ermek'], 'giymek', ['denemek', 'hazırlanmak', 'çalışmak']),
    Pair('itmek', 'çekmek', [], 'dinlemek', ['taşımak', 'vurmak', 'kaldırmak']),
    Pair('konuşmak', 'susmak', ['dinlemek'], 'giymek', ['anlatmak', 'söylemek', 'bağırmak']),
]

# By the expected answer, because answers are saved under it. So each opposite is used once.
PAIRS = {pair.opposite: pair for pair in _PAIRS}
