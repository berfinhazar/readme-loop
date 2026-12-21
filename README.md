<div align="center">

# Readme Loop

**Kod değişir. Belge de onu takip etmeli.**

README tutarsızlıklarını ve olası gizli bilgi sızıntılarını bulan, düzeltme önerilerini LangGraph döngüsünde yeniden değerlendiren geliştirici aracı.

[Hızlı başlangıç](#hızlı-başlangıç) · [Nasıl çalışır?](#nasıl-çalışır) · [GitHub otomasyonu](docs/GITHUB_ACTIONS.tr.md) · [MIT Lisansı](LICENSE)

</div>

---

![Readme Loop: inceleme özeti, düzeltme turları ve belge değişiklikleri](docs/assets/report-preview.jpg)

Readme Loop, depodaki kanıtlardan incelenebilir bir belge önerisi üretir. Her aday, ilk belgeyle aynı kontrollerden geçer. Bulgu sayısını azaltmayan aday reddedilir; önceki iyi öneri korunur.

## Neleri kontrol eder?

| Kontrol | Kanıt | Öneri |
| --- | --- | --- |
| Eski npm komutları | `package.json` script adları | Sınırlı komut eşleştirmesi; belirsizlikte insan incelemesi |
| Değişen Python dosya yolları | Kod bloğundaki `cd`, `python`, `uv run`, `poetry run` ve son committeki Git yeniden adlandırması | Kanıtlanan yeni dosya adına geçiş |
| Eksik ortam değişkeni açıklamaları | `.env.example` değişken adları | Değerleri kopyalamadan açıklama ekleme |
| Bozuk yerel bağlantılar | Depodaki dosyalar | Tek dosya adı eşleşmesi varsa hedef önerme |
| Olası gizli bilgiler | Token örüntüleri, sabit parola benzeri atamalar, özel anahtar blokları | Tanınan değerleri aday dosyalarda maskeleme |
| Eksik `.env` dışlaması | Sınırlı `.gitignore` metin kontrolü | Dışlama kuralı önerme |
| İzlenen ortam dosyaları | Güncel Git indeksi | Elle müdahale gerektiren bulgu oluşturma |

## Hızlı başlangıç

Python 3.11+ gerekir. Klonladığınız depo klasöründe:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock -e .
living-readme examples/security-demo --output output/demo
```

`output/demo/report.html` dosyasını tarayıcıda açın. Windows ortamını `.venv/Scripts/activate` ile etkinleştirebilirsiniz.

Güvenlik örneği yalnızca **yapay değerler** içerir. Kural tabanlı deneme şu sonucu üretir:

```text
İlk analiz          8 bulgu
Güvenlik önerisi    4 bulgu
Komut düzeltmesi   3 bulgu
Ortam açıklaması   1 bulgu
Bağlantı düzeltme  0 bulgu
```

Bu sayılar sabit başarı mesajı değildir; her turdaki aday yeniden taranır. Kaynak dosyalar değiştirilmez; sonuçlar öneri olarak kaydedilir.

## OpenAI modeliyle deneme

```bash
python -m pip install -e '.[ai]'
cp .env.example .env
```

Mevcut `.env` dosyanız varsa üzerine yazmayın. Yerel dosyadaki `OPENAI_API_KEY=` satırına anahtarınızı ekleyin. Modeli `OPENAI_MODEL` satırından seçebilirsiniz; şablondaki değer `gpt-4.1-mini`.

```bash
living-readme examples/security-demo --mode ai --output output/ai
```

AI modunda README düzenlemesini model yapar; güvenlik maskelemesi ve kontroller kural tabanlı kalır. Modele maskelenmiş README, dosya adları, komut adları, değişken adları ve bulgular gönderilir. Taranan kaynak dosyaların içeriği ve ayar `.env` dosyasının içeriği gönderilmez. Örüntüler hassas bilgileri kaçırabileceği için belgeyi sağlayıcıya göndermeden önce inceleyin. API kullanımı hesabınıza ücret yansıtır.

Ayarlar çalıştırılan klasördeki `.env` dosyasından okunur. Başka dosya için `--env-file /tam/yol/.env` kullanın. Mevcut ortam değişkenleri dosyadakilere, `--model` parametresi de `OPENAI_MODEL` ayarına göre önceliklidir.

## Nasıl çalışır?

```mermaid
flowchart LR
    A[README ve depo kanıtları] --> B[Değerlendir]
    B --> C{Bulgu kaldı mı?}
    C -->|Düzeltilebilir ve sınır aşılmadı| D[Adayı düzenle]
    D --> B
    C -->|Tamamlandı, ilerlemedi veya inceleme gerekli| E[Rapor ve öneriler]
```

1. Sınırlı dosya envanteri ve belge kanıtları toplanır.
2. README tutarlılığı ve desteklenen gizli bilgi örüntüleri değerlendirilir.
3. Önce maskeleme ve dışlama kuralı önerileri hazırlanır.
4. Belge kurallarla veya OpenAI modeliyle düzenlenir.
5. Aday yeniden taranır; ilerlemeyen öneri reddedilir.
6. Rapor, belge önerisi, fark dosyası ve kaynak dosya önerileri kaydedilir.

Varsayılan sınır beş düzeltme turudur. Sistem model eğitmez ve ayrı çalıştırmalar arasında öğrenmez.

## Kendi deponuzda kullanım

Hedef klasörde kök düzeyde `README.md` bulunmalı.

```bash
# Kaynak dosyaları değiştirmeden öneri üret
living-readme /depo/klasoru --output output/review

# Düzeltme turu olmadan analiz et
living-readme /depo/klasoru --check --output output/check

# İlk belgede bulgu varsa CI kontrolünü başarısız say
living-readme /depo/klasoru --fail-on-drift --output output/ci
```

| Çıktı | İçerik |
| --- | --- |
| `report.html` | Tur geçmişi ve Markdown önizlemesi içeren çevrimdışı rapor |
| `report.json` | Bulgular, kanıtlar, kapsam ve durma nedeni |
| `README.proposed.md` | Önerilen belge |
| `README.original.md` | Tanınan gizli değerleri maskelenmiş ilk belge |
| `changes.diff` | Maskelenmiş belge farkı |
| `security-proposals/` | Kaynak dosyası ve dışlama kuralı önerileri |
| `workflow.mmd` | LangGraph akış şeması |

Yerel `--apply` seçeneği yalnızca kural modunda, kontroller geçince ve kaynak dosyası önerisi yoksa README'yi güncelleyebilir. Normal kullanımda bu seçenek verilmez. GitHub otomasyonu `--apply` kullanmaz; yalnızca ayrı öneri dalı hazırlar.

Çıkış kodları: `0` kontroller geçti, `1` kalan bulgu veya istenen drift kontrolü başarısız, `2` çalışma/ayar hatası.

## GitHub'da yalnızca öneri PR'ı

**PR (Pull Request)**, değişikliklerin ayrı bir dal üzerinden incelemeye sunulmasıdır. PR açılması, ana dalın değişmesi anlamına gelmez.

Readme Loop action'ı kod gönderiminden sonra çalıştırılabilir. README için doğrulanmış bir aday varsa yalnızca `README.md` içeren **taslak PR** açar veya aynı dala ait öneriyi günceller. Otomatik birleştirme yapmaz. Güvenlik kaynak dosyası önerileri raporda kalır ve PR'a eklenmez.

Öneri bulunmazsa PR açılmaz. Bulgular çözülemezse dosyaya dokunulmaz; inceleme raporu saklanır. Kurulum ve izinler: [GitHub Actions rehberi](docs/GITHUB_ACTIONS.tr.md).

## Kapsam ve sınırlar

- Kontroller statiktir; depo komutları çalıştırılmaz.
- Gizli bilgi tespiti örüntü tabanlıdır. Bulgu, geçerli erişim bilgisi doğrulaması değildir. Aynı değer birden çok kurala eşleşebilir.
- En fazla 200 desteklenen metin dosyası, dosya başına 256 KB ve toplam 5 MB taranır. Atlanan dosyalar JSON raporunda görünür.
- Gerçek `.env` içeriği güvenlik taramasında okunmaz. Ayar yükleyicisi yalnızca seçilen yerel dosyayı okur; Actions otomasyonu hedef deponun `.env` dosyasını yüklemez.
- Git indeksi kontrolü geçmiş commitleri taramaz. Dışlama kuralları izlenen dosyayı kaldırmaz veya sızan anahtarı iptal etmez.
- Raporda ham Markdown HTML ve görsel işleme kapalıdır. Uzak yazı tipi, betik veya görsel yüklenmez.
- Python yeniden adlandırma kontrolü son commitin `HEAD^..HEAD` kanıtını kullanır; tüm kabuk sözdizimlerini veya paket giriş noktalarını çözümlemez.
- Sıfır bulgu, desteklenen kontrollerin geçtiğini gösterir; belgenin tamamının doğru veya uygulamanın güvenli olduğunu kanıtlamaz.

Bilerek sorunlu bırakılan örnekler ve test verileri, projenin tamamı tarandığında bulgu oluşturabilir. CI, bu örnekleri üretim kodu saymak yerine testleri ve ayrı demo akışlarını çalıştırır.

## Geliştirme

```bash
python -m pip install -r requirements.lock -e '.[ai]'
python -m unittest discover -s tests -v
```

AI bağımlılıkları taklit sağlayıcı testleri için gereklidir. Testler ücretli model çağrısı yapmaz.

```text
src/living_readme/
  analysis.py       Depo kanıtları ve README kuralları
  security.py       Gizli bilgi kontrolü ve maskeleme
  workflow.py       LangGraph değerlendirme döngüsü
  automation.py     Geçici Actions ortamında README önerisi
  reporting.py      Çevrimdışı rapor oluşturucu
  report.css        Uyarlanabilir rapor tasarımı
  config.py         Ortam ayarları
  cli.py            Komut satırı ve çıktı dosyaları
examples/           Belge ve güvenlik örnekleri
tests/              İş akışı, otomasyon ve güvenlik testleri
```

## Sonraki adımlar

- Git diff üzerinden yalnızca etkilenen belge bölümlerini inceleme.
- Komutları izole konteynerlerde doğrulama.
- İnsan değerlendirmelerini sonraki önerilerde kullanma.
- API dokümantasyonu ve ek Python komutları için kurallar.

## Lisans

[MIT](LICENSE) © Berfin Hazar
