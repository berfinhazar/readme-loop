# Kod değişikliğinde README öneri PR'ı

PR (Pull Request), ayrı bir daldaki değişikliğin incelenmesi ve istenirse birleştirilmesi için açılan istektir. Taslak PR açmak ana dalı değiştirmez.

Readme Loop action'ı yalnızca `README.md` içeren taslak PR hazırlar. PR'ı otomatik onaylamaz veya birleştirmez. Kaynak dosyası güvenlik önerileri raporda kalır.

## Workflow

Hedef depoda `.github/workflows/readme-loop.yml` oluşturun. `main` yerine test edilmiş Readme Loop commit SHA'sını sabitlemek önerilir.

```yaml
name: README önerileri
on:
  push:
    branches-ignore:
      - 'readme-loop/suggestions/**'
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: readme-loop-${{ github.ref }}
  cancel-in-progress: true

jobs:
  suggest:
    runs-on: ubuntu-latest
    permissions:
      contents: write
      pull-requests: write
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.ref_name }}
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.13'
      - uses: berfinhazar/readme-loop@main
        with:
          mode: rules
```

Bu örnek push yapılan dalı inceler ve öneri PR'ını aynı dala hedefler. Sadece ana dalı izlemek isterseniz `branches-ignore` yerine `branches: [main]` kullanın. `readme-loop/suggestions/` dalları tetiklenmediği için kendi ürettiği öneriyle döngüye girmez.

## Gerekli GitHub izni

Repository **Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests** seçeneği açık olmalı. Bu GitHub ayarı oluşturma ve onaylama iznini aynı seçenek altında sunar; Readme Loop onaylama işlemi yapmaz. Organizasyon politikası bu ayarı kısıtlayabilir.

Workflow yalnızca öneri dalı ve PR için `contents: write` ve `pull-requests: write` ister. Kişisel erişim anahtarı gerekmez; o çalıştırmaya ait `GITHUB_TOKEN` kullanılır.

## AI modu

Hedef deponun Actions secrets bölümünde `OPENAI_API_KEY` tanımladıktan sonra action adımını şu şekilde ayarlayabilirsiniz:

```yaml
      - uses: berfinhazar/readme-loop@main
        with:
          mode: ai
          openai-api-key: ${{ secrets.OPENAI_API_KEY }}
          model: gpt-4.1-mini
```

Anahtar workflow dosyasına veya commit'e yazılmaz. Fork PR'larında anahtar kullanılmaz; bu örnek `pull_request_target` kullanmaz. İlk denemeyi API anahtarı gerektirmeyen `rules` modunda yapmak yeterlidir.

## Ne zaman PR açılır?

- Önerilen README ilk belgeden farklıysa ve desteklenen kontrollerde kalan bulgu yoksa taslak PR hazırlanır.
- Yeni öneri aynı dala ait açık öneri PR'ını günceller; otomatik birleştirme yapmaz.
- README değişikliği yoksa PR açılmaz.
- Bulgular çözülemediyse README değiştirilmez, rapor üretilir.
- Raporlar yedi gün boyunca `readme-loop-report` artifact'inde tutulur.
- PR'da yalnızca `README.md` bulunur. `.env`, raporlar ve `security-proposals/` commit edilmez.

Actions'ın geçici checkout'unda aday README hazırlanır; depo sahibinin ana dalındaki belge, PR birleştirilmeden değişmez. Kurulum workflow dosyasının depoya eklenmesi ayrı bir kurulum değişikliğidir.

## Python dosyası yeniden adlandırma deneyi

Bir test dalında README'nin gösterdiği Python dosyasını `git mv` ile yeniden adlandırın ve commit edin. Action tam Git geçmişiyle son commitin yeniden adlandırma kanıtını okur. README kod bloğunda `cd` ile seçilen klasöre göre eski yolu bulur ve yalnızca o satırı önerir.

Dosya eksik ama doğrulanmış yeniden adlandırma kanıtı yoksa yeni dosya adı uydurulmaz. Testi ayrı dalda yapmak ana daldaki uygulamayı etkilemez.

## Bilinmesi gerekenler

Sıfır bulgu, desteklenen statik kontrollerin geçtiğini gösterir. Depo kodu kurulmaz veya çalıştırılmaz. GitHub'ın varsayılan token'ıyla oluşturulan PR'lar her durumda yeni CI çalıştırmalarını tetiklemez; bu durum ayrı bir GitHub kısıtıdır. PR'ı birleştirmeden önce ilgili projenin testlerini ayrıca çalıştırın.

Kaynaklar: [GitHub workflow izinleri](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository), [create-pull-request](https://github.com/peter-evans/create-pull-request).
