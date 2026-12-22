# JESS Quant AI

[English guide](docs/EN.md) · [2023 incelemesi](docs/review.md) · [Deney çıktısı](docs/results.json)

Binance USDⓈ-M **BTCUSDT** sürekli vadeli sözleşmesi için saatlik araştırma
paneli. FastAPI, Python modellerini ve tarayıcıyı aynı yerel süreçten sunar.
API anahtarı, borsa hesabı veya gerçek emir yolu yoktur. Tahminler yatırım
tavsiyesi değildir. Getiri garantisi yoktur.

## Çalıştırma

Linux x86-64, Python 3.12, libgomp1 ve internet gerekir. Depo kökünde çalışın.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
python -m uvicorn jess.api:app --host 127.0.0.1 --port 8000
```

Docker BuildKit ile alternatif kurulum

```bash
docker build -t jess-quant .
docker run --rm -p 127.0.0.1:8000:8000 -v jess-state:/state jess-quant
```

[Panel](http://127.0.0.1:8000) · [API](http://127.0.0.1:8000/docs)

- Sunucu açıldığında yaklaşık 30 saniyede bir piyasa verisi çeker. Yeni
  kapanışta CPU üzerinde modelleri eğitir. İlk hesaplama bitene kadar bekleyin.
  Grafik açık mumu da gösterebilir. 1G, 3G ve 7G görünümü değiştirir.
- Sağ üstten **Arşiv** seçildiğinde Ocak–Mart 2025 verileri ilk kullanımda
  indirilir. Arşiv tahmini geçmişteki son sinyaldir. Sunucunun canlı simülatörü
  tarayıcıdan bağımsızdır, arşivi okumak sanal hesaba işlem eklemez.
- GET /api/live güncel veri yoksa 503 verir. Eğitim sırasında report boş olabilir.
  GET /api/archive sabit deneyi çalıştırır. Binance bölgesel erişimi veya ağ
  kapalıysa veri uydurulmaz. Arşiv için altı ZIP dosyasını data/ altında
  önbelleğe alabilirsiniz. Dosya adları docs/archive.sha256 içindedir.
- 10.000 USDT ile başlayan tek yerel sanal hesap, her hedef saat için ilk
  kararı SQLite'a kaydeder. Geçmişte kaçırılmış kararları açmaz. Kapanmış
  işlemler bakiyeye yansır. Bekleyen kayıt 1.000 mumluk pencerenin dışında
  kalırsa otomatik hesap durur. Veritabanını yedekleyin. Yeni deney için
  farklı bir dosya seçin, örneğin `export JESS_DB=ikinci.sqlite`.
  .env otomatik yüklenmez. Gizli değerleri repoya eklemeyin.
- Tek Uvicorn worker kullanın. Kimlik doğrulama yoktur. Sunucuyu yalnızca
  yerelde çalıştırın. Lisans ve herkese açık dağıtım kararı beklemededir.

## Yeniden üretim

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m jess.research > data-report.json
sha256sum -c docs/archive.sha256
python -m pip install pytest==9.2.0 ruff==0.17.8
python -m pytest -q
ruff check jess tests
ruff format --check jess tests
```

Testler sentetik girdilerle ağsız çalışır. Araştırma komutu Binance arşivini
kullanır. Tohum 42. Donanım ve sayısal kütüphane sürümleri sonuçları etkileyebilir.
Tam çıktı sinyalleri de içerir. [Özet](docs/results.json) yalnızca sabit deneye aittir.

## Deney ve sınırlamalar

2.160 mum, 270 funding kaydı. Test işlemleri 20 Şubat 2025 00.00 UTC ile
1 Nisan 2025 00.00 UTC arasında, bitiş hariç. Dört ardışık 240 saatlik
blokta toplam 960 tahmin. Canlı paneldeki kayan test ise 3 × 96 saattir.

| Model | Yön doğruluğu | Brier ↓ |
|---|---:|---:|
| Eğitim sıklığı | %29,17 | 0,6695 |
| Son yön | %35,94 | 0,8759 |
| XGBoost | %40,10 | 0,6591 |
| LSTM | %38,02 | 0,6629 |
| GRU | %40,00 | 0,6549 |
| Transformer | %39,69 | 0,6565 |
| JESS | %39,69 | 0,6520 |

| Strateji | Net | En büyük düşüş | Sharpe | İşlem | Kazanan |
|---|---:|---:|---:|---:|---:|
| JESS | −%15,02 | −%16,38 | −5,87 | 97 | %36,08 |
| Her saat yeniden uzun | −%81,71 | −%81,72 | −24,97 | 960 | %33,12 |
| Al ve tut | −%15,00 | −%21,97 | −2,10 | 1 | %0 |
| Nakit | %0 | %0 | — | 0 | — |

**JESS nakdin ve al-tutun gerisinde kaldı.** 62 zararın 56'sında yön ters,
6'sında fiyat etkisi negatif olmamasına rağmen maliyetler ve funding sonrası
sonuç negatifti. İşlem dışı 863 saatin 477'sinde düşük güven, 362'sinde yatay
sınıf, 24'ünde anomali etkili oldu. Kısa örneklem ve kalibre edilmemiş
olasılıklar genelleme için yetersizdir. Yeni eşikleri ayrı, görülmemiş bir
dönemde sınamak gerekir.

## Yöntem ve kaynak kod

- **data.py, features.py** saat sürekliliğini, OHLCV'yi ve 8 saatlik funding
  takvimini denetler. İlk 199 satır ısınmadır. RSI/ATR 14, MACD 12/26/9,
  EMA 20/50/100/200, Bollinger 20 ± 2σ, 72 saatlik tepe-dip Fibonacci,
  24 saatlik hacim ağırlıklı fiyat, getiri oynaklığı, hacim ve fiyat sapmaları
  kullanılır. Açık pozisyon ve 20 seviyeli emir defteri dengesizliği
  (alış−satış)/(alış+satış) yalnızca güncel bağlamdır. Tarihsel eşleri
  bulunmadan modele eklenmez.
- **models.py** PyTorch ile ortak 12 mumluk diziler ve altı eğitim turu,
  XGBoost ile son satırdaki özellikler ve iki basit referans kullanır.
  KMeans, oynaklık ve EMA farkıyla üç göreli rejim öğrenir.
- **research.py** t mumunun kapanışından sonra karar verir. Bir saat bekler.
  Hedef t+2 mumunun açılıştan kapanışa değişimidir. Sınıflar −%0,15 altı,
  [−%0,15, +%0,15) ve üstüdür. Her blokta genişleyen eğitim, iki satır boşluk,
  96 doğrulama saati, iki satır boşluk ve test vardır. Ölçekleme ve kümeleme
  yalnız eğitimde öğrenilir. Rejime göre doğrulama Brier kaybı, 24 gözlem
  ağırlığında genel doğrulama kaybıyla birleştirilir. Ağırlıklar exp(−6 × kayıp)
  ile normalize edilir. Model uyumu diğer modellerle aynı sınıfı seçme oranıdır.
  Güven en yüksek olasılık, belirsizlik normalize entropidir. Yatay sınıfta,
  %46 altı güvende, 4/6 altı uzlaşmada veya mutlak hacim/fiyat sapması 4
  standart sapmayı aşarsa beklenir. Hata grupları nedensellik kanıtlamaz.
- **ledger.py, paper.py** her sinyalde bakiyenin 1 katını kullanır. Her
  yönde 5 baz puan komisyon, 1 yarı spread, 2 kayma uygulanır. Açılışta
  gerçekleşen funding pozisyona işaretli olarak yansıtılır. Bu bir zamanlama
  varsayımıdır. Gerçek sıra, mark fiyatı, dolum, likidasyon ve piyasa etkisi
  modellenmez. Al-tut sabit BTC miktarıyla tek giriş ve çıkış yapar. Sharpe
  sıfır risksiz getiriyle saatlik getirilerden √8760 kullanılarak hesaplanır.
  Düşüş saat sonu bakiyelerinden ölçülür.
- **api.py, web/** FastAPI önbelleği ile yerel ES modülleri ve Canvas
  kullanır. Bu ölçekte ikinci bir uygulama sunucusu ve harici grafik
  servisi gerektirmez. Canlı sinyal her kapanışta güncellenir. Blok bazında
  yeniden eğitilen tarihsel test, sanal hesap geçmişinden farklı olabilir.
