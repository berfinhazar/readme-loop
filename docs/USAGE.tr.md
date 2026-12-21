# Readme Loop — Kullanım rehberi

README tutarsızlıklarını ve olası gizli bilgi sızıntılarını tespit eden, düzeltme önerilerini tekrar değerlendiren LangGraph uygulaması. Chatbot veya Langflow kurulumu gerektirmez.

## Kurulum

Python 3.11+ gerekir. Klonlanan depo klasöründe:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock -e '.[ai]'
```

Windows ortamını `.venv/Scripts/activate` ile etkinleştirin. Harici disk kurulumu etkiliyorsa sanal ortamı yerel diskte oluşturun. macOS örneği: `uv venv /private/tmp/yasayan-readme-venv`, ardından `uv pip install --python /private/tmp/yasayan-readme-venv/bin/python -r requirements.lock -e '.[ai]'`. Geçici ortam silinirse yeniden kurulum gerekir.

## Kalıcı anahtar ayarı

`.env.example` dosyasını `.env` adıyla kopyalayın; mevcut `.env` üzerine yazmayın. Gerçek anahtarınızı yalnızca yerel dosyanızdaki `OPENAI_API_KEY=` satırına ekleyin. Modeli `OPENAI_MODEL` satırından seçebilirsiniz.

Çalıştırıldığınız klasörün `.env` dosyası yüklenir. Başka dosya seçmek için `--env-file /tam/yol/.env` kullanın. İncelenen deponun `.env` dosyası otomatik yüklenmez. Mevcut ortam değişkenleri dosyadakilere göre önceliklidir.

Gerçek `.env` GitHub'a yüklenmez; depoda `.env.example` şablonu bulunur. GitHub Actions'ta AI kullanılacaksa anahtar repository secret olarak ayrıca tanımlanır. Hazır CI API anahtarı kullanmaz.

## Deneme

API kullanmadan:

```bash
living-readme examples/security-demo --output output/security-demo
```

OpenAI ile:

```bash
living-readme examples/security-demo --mode ai --output output/security-ai
```

Çıktı klasöründeki `report.html` dosyasını açın. macOS'ta `open output/security-ai/report.html` kullanılabilir. Rapor çevrimdışı açılır. API kullanımı hesabınıza ücret yansıtır.

## İyileştirme döngüsü

1. README ve sınırlı depo kanıtları analiz edilir.
2. Tanınan gizli değerler maskelenir ve güvenlik dosyası önerileri hazırlanır.
3. Aday dosyalar tekrar taranır.
4. Kalan dokümantasyon sorunları kuralla veya modelle düzeltilir.
5. Bulgular azalmazsa önceki aday korunur; varsayılan beş tur sınırında durulur.
6. İnsan incelemesi için rapor, fark dosyası ve öneriler kaydedilir.

Bu sürüm model eğitmez ve çalıştırmalar arasında öğrenmez.

## Kendi deponuz

```bash
living-readme /depo/klasoru --output output/review
living-readme /depo/klasoru --check --output output/check
```

Kök klasörde `README.md` bulunmalı. Kaynak dosyalar varsayılan olarak değiştirilmez. `security-proposals/` altındaki dosyalar incelenecek önerilerdir. `--apply`, kural modunda kontrolü geçen README'yi uygulayabilir. Güvenlik dosyası önerileri varsa uygulama durur.

Çıkış kodları: `0` desteklenen kontroller geçti, `1` kalan bulgu veya istenen drift denetimi başarısız, `2` çalışma/ayar hatası.

## Kapsam

Anahtar/token örüntüleri, sabit parola benzeri atamalar, özel anahtar blokları ve sınırlı `.gitignore` kontrolü uygulanır. Git indeksinde izlenen `.env` dosyaları ayrıca bildirilir. Gerçek `.env` içeriği güvenlik taramasında okunmaz.

Tanınan değerler model girdisinde ve raporlarda maskelenir. Örüntüler her gizli bilgiyi yakalayamaz. Sıfır bulgu tüm güvenlik açıklarının giderildiğini göstermez. Komutlar çalıştırılmaz; anahtarlar iptal edilmez, Git geçmişi temizlenmez. Örnekler yalnızca yapay değerler içerir.

## Test

```bash
python -m unittest discover -s tests -v
```

Model testleri sağlayıcıyı taklit eder; ücretli API çağrısı yapmaz.
