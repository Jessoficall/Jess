# Prototip incelemesi / Prototype review

`359e8a7` (28.04.2023) yalnızca README.md içeriyor. Önceki
`83b5b0f` tek satırlık başlangıç. Özgün metin archive/2023.md içinde.
The original two commits contain a README only. The archive preserves its bytes.

| Satır / Line | Bulgular / Findings |
|---|---|
| 1–7 | Pine v4 içinde JS CDN modülü çalışmaz. Pine cannot import TensorFlow.js or access browser storage. |
| 11–21 | Tanımsız normalizasyon, tutarsız pencere ve ufuk adları. Undefined scaling and identifiers. Indexing does not establish a future training label. |
| 25–35 | 20/10/1 yoğun katmanlı regresyon taslağı. Translated method and option names are invalid. No recurrent model. |
| 39–53 | 30 özellik beklenirken tek değerlere sarılmış örnekler. Missing aligned windows, asynchronous fit handling and valid persistence. |
| 55–61 | Tek skaler sonuç ve normalleştirilmiş seri. No inverse transform, temporal holdout, uncertainty, costs or evidence of predictive performance. |

Yeni motor yön sınıflandırması yapar. 2023 sonuçlarıyla sayısal kıyas mümkün değil.
The replacement estimates direction. No reproducible legacy score exists.
