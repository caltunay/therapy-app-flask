-- Step-by-step hints for Kelime Çalışması: 200 common picture words get a meaning and a first syllable.
-- Run this before deploying the code that uses it. The old code keeps working after it.

-- 1. New columns. Words without a hint stay empty and are not shown in Kelime Çalışması.
alter table public."speech-therapy-s3-keys"
    add column meaning_hint text
  , add column first_syllable text
  , add constraint hints_come_together
        check ((meaning_hint is null) = (first_syllable is null))
;

-- 2. The hints. A word with several pictures gets the same hint on each.
with
    hints (tr_word, meaning_hint, first_syllable) as (
        values
            ('Albüm', 'Fotoğrafları içinde saklarız.', 'Al')
          , ('Ambulans', 'Hastaları hızla hastaneye taşır.', 'Am')
          , ('Ananas', 'Üstü dikenli, içi sarı, tropikal meyve.', 'A')
          , ('Araba', 'Dört tekerlekli, direksiyonla sürülür.', 'A')
          , ('Asansör', 'Katlar arasında bizi yukarı aşağı taşır.', 'A')
          , ('Aslan', 'Yeleli, ormanların kralı denen hayvan.', 'As')
          , ('Astronot', 'Uzaya giden kişi.', 'As')
          , ('Atlıkarınca', 'Lunaparkta dönen, çocukların bindiği oyuncak.', 'At')
          , ('Avokado', 'Yeşil, yağlı, büyük çekirdekli meyve.', 'A')
          , ('Ayakkabı', 'Dışarı çıkarken ayağımıza giyeriz.', 'A')
          , ('Ayran', 'Yoğurt ve suyla yapılan içecek.', 'Ay')
          , ('Baklava', 'Fıstıklı ya da cevizli, şerbetli tatlı.', 'Bak')
          , ('Balık', 'Denizde yaşar, oltayla tutarız.', 'Ba')
          , ('Balkon', 'Evin dışarıya açılan, korkuluklu bölümü.', 'Bal')
          , ('Balon', 'Şişiririz, ipini bırakınca uçar.', 'Ba')
          , ('Balta', 'Odun kesmeye yarayan saplı alet.', 'Bal')
          , ('Banyo', 'Evde yıkandığımız yer.', 'Ban')
          , ('Baston', 'Yürürken dayandığımız değnek.', 'Bas')
          , ('Bavul', 'Yolculukta eşyalarımızı içine koyarız.', 'Ba')
          , ('Bayrak', 'Her ülkenin direğe çekilen simgesi.', 'Bay')
          , ('Bebek', 'Yeni doğmuş küçük çocuk.', 'Be')
          , ('Bere', 'Kışın başımıza giyeriz, yünden örülür.', 'Be')
          , ('Beşik', 'Küçük çocuk içinde sallanarak uyur.', 'Be')
          , ('Biber', 'Yeşil ya da kırmızı, bazen acı sebze.', 'Bi')
          , ('Biberon', 'Bebek sütünü bununla içer.', 'Bi')
          , ('Bilezik', 'Kola takılan takı.', 'Bi')
          , ('Bisiklet', 'İki tekerlekli, pedal çevirerek süreriz.', 'Bi')
          , ('Bisküvi', 'Paketten çıkan, ince, kuru, tatlı yiyecek.', 'Bis')
          , ('Böcek', 'Altı bacaklı çok küçük hayvan.', 'Bö')
          , ('Böğürtlen', 'Dikenli çalıda yetişen siyah, küçük meyve.', 'Bö')
          , ('Bornoz', 'Banyodan çıkınca giydiğimiz havlu giysi.', 'Bor')
          , ('Brokoli', 'Küçük ağaca benzeyen yeşil sebze.', 'Bro')
          , ('Bulut', 'Gökyüzünde beyaz durur, yağmur getirir.', 'Bu')
          , ('Çamur', 'Toprak ıslanınca olur, ayakkabıyı kirletir.', 'Ça')
          , ('Çanta', 'Eşyalarımızı koyup elde ya da omuzda taşırız.', 'Çan')
          , ('Çarşaf', 'Yatağın üstüne serilen ince örtü.', 'Çar')
          , ('Çatı', 'Evin en üstünü örter.', 'Ça')
          , ('Çaydanlık', 'İki katlıdır, altında su kaynar, üstünde dem olur.', 'Çay')
          , ('Ceket', 'Gömleğin üstüne giyilen kollu, önü açık giysi.', 'Ce')
          , ('Çiçek', 'Vazoya koyarız, güzel kokar.', 'Çi')
          , ('Çikolata', 'Kakaodan yapılan tatlı yiyecek.', 'Çi')
          , ('Çilek', 'Üstü benekli, küçük kırmızı meyve.', 'Çi')
          , ('Çizme', 'Kışın giyilen, dize doğru uzanan ayakkabı.', 'Çiz')
          , ('Cımbız', 'Kaş almaya yarayan küçük alet.', 'Cım')
          , ('Çorba', 'Kaşıkla içilen sıcak, sulu yemek.', 'Çor')
          , ('Dalga', 'Rüzgâr denizde bunu yapar, kıyıya vurur.', 'Dal')
          , ('Davul', 'Vurarak çalınan, gürültülü müzik aleti.', 'Da')
          , ('Defter', 'İçine yazı yazdığımız boş yapraklar.', 'Def')
          , ('Deve', 'Çölde yaşayan hörgüçlü hayvan.', 'De')
          , ('Diploma', 'Okulu bitirince verilen belge.', 'Dip')
          , ('Doktor', 'Hastaları muayene eder.', 'Dok')
          , ('Dondurma', 'Külahta yenen soğuk tatlı.', 'Don')
          , ('Düğme', 'Gömleğin önünü bununla ilikleriz.', 'Düğ')
          , ('Dürbün', 'Uzağı yakın gösterir, iki gözle bakılır.', 'Dür')
          , ('Duvar', 'Odanın dört yanını çevirir, üstüne resim asılır.', 'Du')
          , ('Ekmek', 'Fırından alınır, dilimlenip yenir.', 'Ek')
          , ('Etek', 'Kadınların belden aşağı giydiği paçasız giysi.', 'E')
          , ('Fincan', 'Türk kahvesi bununla içilir.', 'Fin')
          , ('Fırça', 'Boya sürmeye ya da saç taramaya yarar.', 'Fır')
          , ('Fırın', 'İçinde ekmek ve börek pişer.', 'Fı')
          , ('Fotoğraf', 'Makineyle çekilir, çerçeveye konur.', 'Fo')
          , ('Gardırop', 'Giysilerimizi içine astığımız dolap.', 'Gar')
          , ('Gelinlik', 'Düğünde giyilen beyaz elbise.', 'Ge')
          , ('Gemi', 'Denizde yolcu ve yük taşır, çok büyüktür.', 'Ge')
          , ('Geyik', 'Dallı boynuzları olan orman hayvanı.', 'Ge')
          , ('Gitar', 'Altı telli, kucakta çalınan müzik aleti.', 'Gi')
          , ('Gökdelen', 'Çok katlı, çok yüksek bina.', 'Gök')
          , ('Gömlek', 'Önü düğmeli, yakalı, kollu giysi.', 'Göm')
          , ('Gözlük', 'Daha iyi görmek için takarız.', 'Göz')
          , ('Halı', 'Yere serilen desenli, dokuma örtü.', 'Ha')
          , ('Hamburger', 'Yuvarlak ekmek arasında köfte.', 'Ham')
          , ('Harita', 'Ülkeleri ve yolları gösteren çizim.', 'Ha')
          , ('Havuç', 'Turuncu sebze, tavşanlar sever.', 'Ha')
          , ('Havuz', 'İçinde yüzdüğümüz, suyla dolu yapı.', 'Ha')
          , ('Helikopter', 'Tepesindeki pervaneyle havalanan araç.', 'He')
          , ('Heykel', 'Taştan ya da bronzdan yapılan sanat eseri.', 'Hey')
          , ('Hırka', 'Önü açık, örgü üst giysisi.', 'Hır')
          , ('Hoparlör', 'Müziğin sesi buradan çıkar.', 'Ho')
          , ('Hortum', 'Bahçeyi bununla sularız, uzun ve esnektir.', 'Hor')
          , ('İnek', 'Süt veren büyük çiftlik hayvanı.', 'İ')
          , ('İplik', 'Dikiş dikmek ya da örgü örmek için kullanılır.', 'İp')
          , ('Kablo', 'Elektriği taşıyan, dışı kaplı tel.', 'Kab')
          , ('Kafes', 'İçinde kuş beslenen telli kutu.', 'Ka')
          , ('Kahve', 'Uykumuzu açan, koyu renkli, sıcak içecek.', 'Kah')
          , ('Kaktüs', 'Çölde yetişen dikenli bitki.', 'Kak')
          , ('Kanepe', 'Salonda iki üç kişinin yan yana oturduğu eşya.', 'Ka')
          , ('Kaplan', 'Turuncu ve siyah çizgili, büyük yırtıcı.', 'Kap')
          , ('Karga', 'Gak diye öten siyah kuş.', 'Kar')
          , ('Karnabahar', 'Beyaz başlı, çiçeğe benzeyen sebze.', 'Kar')
          , ('Kartal', 'Keskin gözlü, büyük, yırtıcı kuş.', 'Kar')
          , ('Kaşık', 'Çorbayı bununla içeriz.', 'Ka')
          , ('Kavanoz', 'Reçel ve turşu konan kapaklı cam kap.', 'Ka')
          , ('Kavun', 'Yazın peynirle yenen, tatlı kokulu, büyük meyve.', 'Ka')
          , ('Kayısı', 'Malatya''nın ünlü turuncu meyvesi.', 'Ka')
          , ('Kaykay', 'Üstünde ayakta durulan dört tekerlekli tahta.', 'Kay')
          , ('Kedi', 'Miyavlayan, bıyıklı ev hayvanı.', 'Ke')
          , ('Kelebek', 'Renkli kanatlı, çiçekten çiçeğe uçan böcek.', 'Ke')
          , ('Keman', 'Çeneye dayanıp yayla çalınan müzik aleti.', 'Ke')
          , ('Kemer', 'Pantolon düşmesin diye bele takılır.', 'Ke')
          , ('Kemik', 'Vücudumuzu ayakta tutan sert parça.', 'Ke')
          , ('Kitap', 'Sayfalarını çevirerek okuruz.', 'Ki')
          , ('Kitaplık', 'Okuduklarımızı raflarına dizeriz.', 'Ki')
          , ('Klima', 'Yazın odayı serinleten cihaz.', 'Kli')
          , ('Koltuk', 'Salonda oturduğumuz yumuşak, kollu eşya.', 'Kol')
          , ('Köpek', 'Havlayan, eve bekçilik eden hayvan.', 'Kö')
          , ('Köprü', 'Nehrin iki yanını birleştirir, üstünden geçeriz.', 'Köp')
          , ('Korkuluk', 'Balkonun kenarında düşmeyi önleyen parmaklık.', 'Kor')
          , ('Kravat', 'Takım elbiseyle boyna bağlanır.', 'Kra')
          , ('Kulak', 'Sesleri bununla duyarız, başın iki yanındadır.', 'Ku')
          , ('Kulaklık', 'Müziği tek başımıza dinlemek için takarız.', 'Ku')
          , ('Küpe', 'Kulağa takılan takı.', 'Kü')
          , ('Kurabiye', 'Fırında pişen, çayla yenen küçük tatlı.', 'Ku')
          , ('Kurbağa', 'Zıplayan, vıraklayan yeşil hayvan.', 'Kur')
          , ('Kurdele', 'Hediye paketini ya da saçı bağlayan süslü şerit.', 'Kur')
          , ('Kutu', 'İçine eşya koyup kapağını kapatırız.', 'Ku')
          , ('Kütüphane', 'Buradan ödünç kitap alırız, sessiz olunur.', 'Kü')
          , ('Kuzu', 'Koyunun yavrusu.', 'Ku')
          , ('Lahana', 'Yapraklarından sarma yapılan yuvarlak sebze.', 'La')
          , ('Lale', 'Baharda açan, İstanbul''un simgesi çiçek.', 'La')
          , ('Limon', 'Sarı, çok ekşi meyve.', 'Li')
          , ('Limonata', 'Yazın içilen, ekşi meyveden yapılan soğuk içecek.', 'Li')
          , ('Mağara', 'Dağın içindeki karanlık, doğal boşluk.', 'Ma')
          , ('Makarna', 'Suda haşlanır, sosla yenir.', 'Ma')
          , ('Mandalina', 'Kışın yenen, kolay soyulan küçük turuncu meyve.', 'Man')
          , ('Mangal', 'Bahçede kömürle et pişirmeye yarar.', 'Man')
          , ('Mantar', 'Şapkası ve sapı vardır, pizzaya konur.', 'Man')
          , ('Marangoz', 'Tahtadan masa ve dolap yapan usta.', 'Ma')
          , ('Menü', 'Lokantada yemek seçmek için bakarız.', 'Me')
          , ('Merdiven', 'Basamak basamak yukarı çıkarız.', 'Mer')
          , ('Mikrofon', 'Şarkıcı sesini duyurmak için eline alır.', 'Mik')
          , ('Mısır', 'Sarı taneli, koçanı haşlanıp yenir.', 'Mı')
          , ('Motosiklet', 'İki tekerlekli, hızlı, kaskla binilen araç.', 'Mo')
          , ('Müze', 'Eski eserleri görmek için gezeriz.', 'Mü')
          , ('Nehir', 'Denize doğru akan büyük su.', 'Ne')
          , ('Oklava', 'Hamuru açtığımız ince, uzun sopa.', 'Ok')
          , ('Olta', 'Balık tutmaya yarayan iğneli çubuk.', 'Ol')
          , ('Önlük', 'Yemek yaparken üstümüz kirlenmesin diye takarız.', 'Ön')
          , ('Ördek', 'Vak vak diye öten, suda yüzen kuş.', 'Ör')
          , ('Otobüs', 'Duraktan bindiğimiz büyük yolcu aracı.', 'O')
          , ('Palyaço', 'Kırmızı burunlu, sirkte güldüren kişi.', 'Pal')
          , ('Pamuk', 'Beyaz, yumuşak, tarlada yetişir.', 'Pa')
          , ('Pantolon', 'İki paçalı alt giysisi.', 'Pan')
          , ('Papağan', 'Söylenen sözleri tekrar eden kuş.', 'Pa')
          , ('Papatya', 'Beyaz yapraklı, ortası sarı kır çiçeği.', 'Pa')
          , ('Parfüm', 'Güzel kokmak için sıkarız.', 'Par')
          , ('Pasta', 'Doğum gününde üstüne mum dikilir.', 'Pas')
          , ('Patlıcan', 'Mor sebze, karnıyarığı yapılır.', 'Pat')
          , ('Peçete', 'Yemekte ağzımızı bununla sileriz.', 'Pe')
          , ('Pencere', 'Camından dışarı bakarız.', 'Pen')
          , ('Penguen', 'Buzda yaşayan, uçamayan siyah beyaz kuş.', 'Pen')
          , ('Perde', 'Camın önüne asılan kumaş.', 'Per')
          , ('Peynir', 'Sütten yapılır, kahvaltıda yenir.', 'Pey')
          , ('Piramit', 'Mısır''daki üçgen yüzlü dev taş yapı.', 'Pi')
          , ('Piyano', 'Siyah ve beyaz tuşlu büyük müzik aleti.', 'Pi')
          , ('Pizza', 'İtalya''dan gelen, dilimlenen yuvarlak hamur işi.', 'Piz')
          , ('Pırasa', 'Uzun, beyaz saplı, yeşil yapraklı kış sebzesi.', 'Pı')
          , ('Pusula', 'Kuzeyi gösteren alet.', 'Pu')
          , ('Restoran', 'Dışarıda yemek yediğimiz yer.', 'Res')
          , ('Saksı', 'İçine toprak koyup çiçek ekeriz.', 'Sak')
          , ('Sandalye', 'Masanın yanında duran, dört ayaklı, arkalıklı eşya.', 'San')
          , ('Sandviç', 'Ekmek arasına peynir, domates koyarak yaparız.', 'Sand')
          , ('Saat', 'Zamanı gösterir.', 'Sa')
          , ('Şemsiye', 'Yağmurda ıslanmamak için tutarız.', 'Şem')
          , ('Sepet', 'Pikniğe götürülen, örülmüş, saplı kap.', 'Se')
          , ('Sincap', 'Ağaçta yaşayan, fındık seven, kabarık kuyruklu hayvan.', 'Sin')
          , ('Şişe', 'Su ve süt konan, dar ağızlı kap.', 'Şi')
          , ('Sosis', 'Ekmek arasında hardalla yenen uzun et ürünü.', 'So')
          , ('Stadyum', 'Futbol maçlarının oynandığı büyük yer.', 'Stad')
          , ('Sucuk', 'Yumurtayla pişirilen baharatlı et.', 'Su')
          , ('Süpürge', 'Yerdeki tozu ve çöpü toplar.', 'Sü')
          , ('Sürahi', 'Sofrada suyu bardağa bundan dökeriz.', 'Sü')
          , ('Taksi', 'Ücret ödeyip bindiğimiz araba.', 'Tak')
          , ('Tarçın', 'Sahlebin üstüne serpilen kahverengi baharat.', 'Tar')
          , ('Tavşan', 'Uzun kulaklı, zıplayan hayvan.', 'Tav')
          , ('Tavuk', 'Yumurtası ve eti yenen çiftlik hayvanı.', 'Ta')
          , ('Tekerlek', 'Arabanın altında döner.', 'Te')
          , ('Teleferik', 'Dağa halatla çıkan kabin.', 'Te')
          , ('Televizyon', 'Dizi ve haber izlediğimiz ekran.', 'Te')
          , ('Tencere', 'Ocakta içinde yemek pişer, kapaklıdır.', 'Ten')
          , ('Terazi', 'Manav meyveleri bununla tartar.', 'Te')
          , ('Tereyağı', 'Sütten yapılır, ekmeğe sürülür.', 'Te')
          , ('Termos', 'Çayı saatlerce sıcak tutar.', 'Ter')
          , ('Testere', 'Tahta kesen dişli alet.', 'Tes')
          , ('Tilki', 'Kızıl tüylü, kurnazlığıyla bilinen hayvan.', 'Til')
          , ('Timsah', 'Nehirde yaşayan, keskin dişli, uzun sürüngen.', 'Tim')
          , ('Traktör', 'Çiftçinin tarlada sürdüğü araç.', 'Trak')
          , ('Tünel', 'Dağın içinden geçen yol.', 'Tü')
          , ('Tuvalet', 'Evde sifonu olan küçük oda.', 'Tu')
          , ('Uçurtma', 'Rüzgârda ipiyle havalandırılan oyuncak.', 'U')
          , ('Yaprak', 'Ağacın dalında yeşildir, sonbaharda düşer.', 'Yap')
          , ('Yarasa', 'Gece uçan, baş aşağı uyuyan hayvan.', 'Ya')
          , ('Yatak', 'Gece üstünde uyuruz.', 'Ya')
          , ('Yelek', 'Gömleğin üstüne giyilen kolsuz giysi.', 'Ye')
          , ('Yengeç', 'Yan yan yürüyen, kıskaçlı deniz canlısı.', 'Yen')
          , ('Yılan', 'Ayakları olmayan, sürünen hayvan.', 'Yı')
          , ('Yıldırım', 'Fırtınada gökten yere düşen elektrik.', 'Yıl')
          , ('Yumurta', 'Tavuktan gelir, kahvaltıda haşlanır.', 'Yu')
          , ('Yunus', 'Denizde zıplayan, insanlara dost, zeki hayvan.', 'Yu')
          , ('Yüzük', 'Nişanda parmağa takılır.', 'Yü')
          , ('Zeytin', 'Kahvaltıda yenen siyah ya da yeşil, çekirdekli yiyecek.', 'Zey')
    )

update public."speech-therapy-s3-keys"
set
    meaning_hint = hints.meaning_hint
  , first_syllable = hints.first_syllable
from
    hints
where true
    and "speech-therapy-s3-keys".tr_word = hints.tr_word
    and "speech-therapy-s3-keys".is_confirmed
;

-- Stops and undoes everything if a word was not found
do $$
begin
    if (
        select
            count(distinct "speech-therapy-s3-keys".tr_word)
        from
            public."speech-therapy-s3-keys"
        where true
            and "speech-therapy-s3-keys".meaning_hint is not null
    ) <> 200 then
        raise exception 'Expected hints on 200 words';
    end if;
end
$$;

-- 3. One random picture word that has hints. Runs as the caller, like random_word.
create function public.random_hinted_word()
returns table (s3_key text, tr_word text, meaning_hint text, first_syllable text)
language sql
volatile
set search_path = ''
as $$
    select
        "speech-therapy-s3-keys".s3_key
      , "speech-therapy-s3-keys".tr_word
      , "speech-therapy-s3-keys".meaning_hint
      , "speech-therapy-s3-keys".first_syllable
    from
        public."speech-therapy-s3-keys"
    where true
        and "speech-therapy-s3-keys".is_confirmed
        and "speech-therapy-s3-keys".meaning_hint is not null
    order by random()
    limit 1
$$;
