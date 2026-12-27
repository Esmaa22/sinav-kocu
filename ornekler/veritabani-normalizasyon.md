# Neden normalizasyon?

Normalizasyon, bir veritabanındaki tekrarı azaltmak için tabloları kurallara göre bölme işlemidir. Aynı bilginin birden çok satırda tutulması güncelleme, ekleme ve silme anomalilerine yol açar.

Güncelleme anomalisi, tekrar eden bilginin bazı satırlarda değişip bazılarında eski kalmasıdır. Ekleme anomalisi, bir bilgiyi girebilmek için ilgisiz başka bir bilgiye ihtiyaç duyulmasıdır. Silme anomalisi, bir satır silinirken saklanması gereken başka bir bilginin de kaybolmasıdır.

# İşlevsel bağımlılık

A niteliğinin değeri bilindiğinde B niteliğinin değeri tek olarak belirleniyorsa B, A'ya işlevsel olarak bağımlıdır. Bu durum A → B biçiminde yazılır. Örneğin OgrenciNo → OgrenciAdi bağımlılığı vardır, ama OgrenciAdi → OgrenciNo bağımlılığı yoktur; çünkü aynı adı taşıyan iki öğrenci olabilir.

# Birinci normal form (1NF)

Bir tablonun 1NF'de olması için her hücrede tek ve bölünemez bir değer bulunmalıdır. Telefon sütununda virgülle ayrılmış iki numara tutmak 1NF'yi bozar.

# İkinci normal form (2NF)

Bir tablo 1NF'deyse ve anahtar olmayan her nitelik birincil anahtarın tamamına bağımlıysa 2NF'dedir. Anahtarın yalnızca bir parçasına bağımlı olmaya kısmi bağımlılık denir. Birincil anahtarı tek sütundan oluşan ve 1NF'de olan bir tablo kendiliğinden 2NF'dedir.

Örnek: Anahtarı (OgrenciNo, DersKodu) olan bir not tablosunda DersAdi yalnızca DersKodu'na bağımlıdır. Bu bir kısmi bağımlılıktır; DersAdi ayrı bir Ders tablosuna taşınmalıdır.

# Üçüncü normal form (3NF)

Bir tablo 2NF'deyse ve anahtar olmayan nitelikler arasında geçişli bağımlılık yoksa 3NF'dedir. Geçişli bağımlılık, anahtar olmayan bir niteliğin anahtara başka bir anahtar olmayan nitelik üzerinden bağlanmasıdır.

Örnek: OgrenciNo → BolumKodu ve BolumKodu → BolumAdi ise BolumAdi, OgrenciNo'ya geçişli olarak bağımlıdır. Çözüm, bölüm bilgilerini ayrı bir Bolum tablosuna almaktır.

# Ne zaman normalizasyondan vazgeçilir?

Normalizasyon tablo sayısını artırır, bu da sorgularda daha çok JOIN işlemi gerektirir. Okuma hızının çok önemli olduğu raporlama sistemlerinde bilinçli olarak tekrar bırakılabilir. Buna denormalizasyon denir.
