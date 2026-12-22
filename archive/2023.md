//@version=4 

study("Derin Öğrenme Gerileme Göstergesi", bindirme=true)

// tensorflow.js kitaplığını yükle

tf = import("https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@3.11.0/dist/tf.min.js")

// Giriş parametrelerini tanımlayın

lookback_period = input(title="Geri İnceleme Süresi", type=input.integer, defval=30)

tahmin_horizon = input(title="Tahmin Ufku", type=input.integer, defval=1)

// Giriş veri kaynağını tanımla

kaynak = normalleştir (kapat)

girdiler = dizi.from(kaynak[0:geri bakma_dönemi])

çıktılar = array.from(kaynak[prediction_horizon:prediction_horizon+1])

// sinir ağı modelini tanımla

model = tf.sıralı()

model.add(tf.layers.dense({units: 20, aktivasyon: 'relu', inputShape: [lookback_period]}))

model.add(tf.layers.dense({birimler: 10, aktivasyon: 'relu'}))

model.add(tf.layers.dense({birimler: 1}))

model.compile({kayıp: 'meanSquaredError', optimizer: 'adam'})

// modeli eğit

xTrain = tf.tensor(inputs.map((giriş) => [giriş]))

yTrain = tf.tensor(outputs.map((output) => [output]))

model.fit(xTrain, yTrain, {dönemler: 100, ayrıntılı: doğru})

// Modeli kaydet

model.save('localstorage://my-model')

// modeli yükle

model =bekliyor tf.loadLayersModel('localstorage://my-model')

// tahminler oluştur

xPredict = tf.tensor([girişler])

yPredict = model.predict(xPredict).dataSync()[0]

// Sonuçları çiz

plot(seri=kaynak, renk=renk.beyaz, çizgi genişliği=2, başlık="Fiyat")

plot(series=yPredict, color=color.green, linewidth=2, title="Tahmin")
