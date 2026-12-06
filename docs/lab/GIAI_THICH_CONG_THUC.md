# Giải thích công thức và cách đọc kết quả

Tài liệu này giải thích từng công thức trong báo cáo Word: công thức viết ra để làm gì, từng ký hiệu nghĩa gì, và nó
nối vào kết quả thực nghiệm ở chương nào. Đọc kèm `TieuLuan_DeTai15_AgriScanLab.docx`.

Nguồn tham chiếu: slide môn TH81118 trong `Documents/#6 Hệ thống thị giác máy tính/TaiLieu`
(Chương 2 Image Formation, Chương 3 Global Representation, Chương 4 Finding/Describing Local Features) và báo cáo Lab 6.

Bản Word của tài liệu này: `GIAI_THICH_CONG_THUC.docx`, sinh bằng `python3 docs/lab/make_formula_notes_docx.py`.

---

## 1. Vì sao dùng HSV chứ không dùng RGB

Slide Chương 2 đưa một ví dụ: cùng một hộp đỏ, chụp ngoài nắng được RGB (220, 22, 22), chụp trong bóng râm được
RGB (90, 9, 9). Cả ba số đều đổi. Cùng hai ảnh đó ở HSV là (H 0, S 230, V 220) và (H 0, S 229, V 90): chỉ V đổi.

HSV tách được "màu gì" khỏi "sáng bao nhiêu", còn RGB thì trộn lẫn hai thứ đó. Ảnh chụp ngoài vườn có nắng, bóng cây,
bóng người nên đây là lựa chọn đúng.

### 1.1. Công thức

$$V=\max(R,G,B),\quad \Delta=\max(R,G,B)-\min(R,G,B)$$

$$S=\frac{\Delta}{V}\ (V>0),\quad S=0\ (V=0)$$

$$H=60^\circ\left(\frac{G-B}{\Delta}\bmod 6\right)\ \text{khi}\ \max=R$$

$$H=60^\circ\left(\frac{B-R}{\Delta}+2\right)\ \text{khi}\ \max=G$$

$$H=60^\circ\left(\frac{R-G}{\Delta}+4\right)\ \text{khi}\ \max=B$$

Đọc từng dòng:

- **V** là kênh mạnh nhất, tức độ sáng của điểm ảnh. Không cần tính trung bình ba kênh.
- **Δ** là khoảng cách giữa kênh mạnh nhất và yếu nhất. Δ = 0 nghĩa là ba kênh bằng nhau, tức màu xám.
- **S** = Δ/V, nên S = 0 đúng khi Δ = 0 (xám). S càng lớn thì màu càng thuần. Mẫu số V nên phải chặn trường hợp V = 0.
- **H** là một góc. Ba dòng ứng với ba trường hợp kênh nào đang mạnh nhất. Vì là góc nên H quay vòng: đỏ ở 0° và
  cũng ở 360°.

### 1.2. Ba cái bẫy khi dùng OpenCV

1. **Thang đo.** OpenCV để H trong [0,180), không phải [0,360). S và V trong [0,255]. Nếu viết công thức theo độ rồi
   đưa thẳng vào `cv2.calcHist` với range [0,360] thì nửa lược đồ rỗng.
2. **Đỏ bị cắt làm hai.** Vì H là góc, đỏ nằm ở cả bin đầu và bin cuối. Hai ảnh cùng màu đỏ có thể ra histogram khác
   nhau chỉ vì lệch một chút quanh 0/180. Cách sửa: gộp bin đầu với bin cuối, hoặc dịch thang
   `H' = (H + 90) mod 180` để đỏ vào giữa.
3. **Điểm xám dồn vào bin 0.** Điểm ảnh trắng, xám, đen không có hue xác định, nhưng công thức vẫn trả một số. Không
   mask thì cả đám dồn vào bin 0 và bin đó thành "bin rác". Slide Chương 3 dùng mask `S ≥ 40, V ≥ 40`.

Công thức dịch thang dùng trong báo cáo:

$$H'=(H+90)\bmod 180$$

### 1.3. Lược đồ màu

$$H_b=\frac{1}{N}\sum_{i=1}^{N}\mathbf{1}[h_i\in b],\quad \sum_b H_b=1$$

`1[...]` là hàm chỉ báo: đúng thì 1, sai thì 0. Vậy H_b chỉ là tỉ lệ điểm ảnh rơi vào bin b. Chia cho N để ảnh 100×100
và 500×500 của cùng vật ra cùng vectơ.

Điều quan trọng: công thức này không có toạ độ (x, y). Đó là lý do histogram bất biến với dịch, xoay, lật, đổi kích
thước. Slide Chương 3 minh hoạ bằng ba bức ảnh sọc (thẳng, xoay 35°, xáo trộn từng điểm ảnh): intersection của cả ba
đều bằng 1,00.

Cũng chính vì không có toạ độ mà HSV không thể nói vết bệnh nằm ở đâu, và nếu nền chiếm phần lớn khung hình thì
histogram mô tả nền nhiều hơn mô tả lá. Đây là gốc của toàn bộ vấn đề trong đề tài 15.

### 1.4. Chọn số bin

- 1 chiều, 8 bin: rẻ, nhưng đỏ và hồng chập vào nhau.
- 2 chiều (hue × saturation), 8×4 = 32 ô.
- 3 chiều, 8×8×8 = 512 ô: tách màu tốt hơn nhưng nhiều ô rỗng khi ảnh ít điểm ảnh.

Số ô là tích số bin trên từng trục, nên tăng chiều rất nhanh. Quy tắc ở slide: chọn số bin nhỏ nhất còn tách được vật
cần tách, bắt đầu ở 16×16 cho hue và saturation.

Báo cáo dùng 8×8×8 (512) cộng 9 moment màu (mean, std, skew của ba kênh B, G, R), tổng 521 chiều.

---

## 2. Ba độ đo so sánh hai lược đồ

Cả ba so từng bin, không nhìn vị trí. Ví dụ tính tay dưới đây lấy đúng số trong slide Chương 3.

| Bin | H | K | min(H,K) | (H−K)²/(H+K) | √(H·K) |
|---|---|---|---|---|---|
| 1 | 0,20 | 0,30 | 0,20 | 0,020 | 0,245 |
| 2 | 0,50 | 0,40 | 0,40 | 0,011 | 0,447 |
| 3 | 0,20 | 0,10 | 0,10 | 0,033 | 0,141 |
| 4 | 0,10 | 0,20 | 0,10 | 0,033 | 0,141 |
| **Tổng** | 1,00 | 1,00 | **0,80** | **0,098** | **0,975** |

$$S(H,K)=\sum_b \min(H_b,K_b)=0{,}80$$

$$ \chi^2(H,K)=\sum_b \frac{(H_b-K_b)^2}{H_b+K_b}=0{,}098$$

$$d_B(H,K)=\sqrt{\ 1-\sum_b\sqrt{H_bK_b}\ }=0{,}158$$

Cách nhớ:

- **Intersection** lấy phần chồng lên nhau của hai lược đồ. Bằng 1 khi trùng khít, 0 khi không chia bin nào. Càng lớn
  càng giống.
- **Chi-square** chia bình phương hiệu cho tổng, nên bin nào có nhiều điểm ảnh thì được bớt trọng số. Bằng 0 khi trùng.
  Càng nhỏ càng giống.
- **Bhattacharyya** lấy căn của tích, cộng lại, rồi lấy 1 trừ đi và căn lần nữa. Kết quả là một khoảng cách, bằng 0 khi
  trùng. Càng nhỏ càng giống.

Lưu ý khi dùng OpenCV: `HISTCMP_CHISQR_ALT` trả **gấp đôi** giá trị tính theo công thức trên. Nếu so số với báo cáo
mà thấy lệch đúng 2 lần thì không phải lỗi code.

Điểm chung của cả ba: chỉ so từng bin nên không phân biệt được hai ảnh có cùng bảng màu nhưng bố cục khác. Một bông
hoa đỏ trên nền xanh và một cái xô đỏ trên nền xanh có thể cho cùng histogram.

---

## 3. HOG

HOG mô tả hướng của cạnh, không mô tả màu. Slide Chương 4 dạy bản SIFT-like: mảnh 16×16, 4×4 ô, mỗi ô 8 hướng,
128 số. Báo cáo dùng cấu hình lớn hơn cho ảnh 128×128.

$$g_x=I(x+1,y)-I(x-1,y),\quad g_y=I(x,y+1)-I(x,y-1)$$

$$m=\sqrt{g_x^{2}+g_y^{2}},\quad \theta=\text{atan2}(g_y,g_x)\bmod \pi$$

$$h_c[b]=\sum_{p\in c} m_p\ \mathbf{1}[\theta_p\in b]$$

$$v=\frac{v}{\sqrt{\|v\|^{2}+\varepsilon}},\quad v=\min(v,0{,}2),\quad v=\frac{v}{\sqrt{\|v\|^{2}+\varepsilon}}$$

Đọc từng dòng:

- **g_x, g_y** là hiệu hai điểm ảnh kề, tức đạo hàm rời rạc. Trong code dùng Sobel ksize = 3 cho đỡ nhiễu, nhưng công
  thức viết dạng hiệu cho dễ hiểu.
- **m** là độ mạnh của cạnh, **θ** là hướng của cạnh. Lấy `mod π` nghĩa là dùng hướng không dấu: cạnh chuyển từ tối
  sang sáng và từ sáng sang tối được coi là cùng một hướng. Nhờ vậy số bin chỉ cần 8 hoặc 9 thay vì 16.
- **h_c[b]** là histogram của một ô: mỗi điểm ảnh bỏ một phiếu vào bin chứa θ, phiếu nặng bằng m. Cạnh mạnh có tiếng
  nói hơn cạnh yếu.
- **Chuẩn hoá khối** làm ba bước đúng thứ tự này, không phải một bước. Chia cho độ dài vectơ để khử tương phản, cắt
  ngưỡng 0,2 để giảm ảnh hưởng của một bin quá trội, rồi chia lại để vectơ về độ dài 1.

Vì sao chuẩn hoá khối quan trọng (câu hỏi hay gặp khi bảo vệ):

- **Cộng thêm hằng số vào mọi điểm ảnh** (trời sáng hơn): hiệu hai điểm ảnh kề không đổi, nên m không đổi, nên vectơ
  HOG không đổi. Lab 6 đo được sai khác 0,000 khi cộng 50 vào mọi điểm ảnh.
- **Nhân tương phản với hệ số k**: mọi m nhân k, cả vectơ khối nhân k, nhưng phép chia cho độ dài triệt tiêu k. Lab 6
  đo được sai khác 0,000 khi nhân tương phản 1,5. Nếu không chuẩn hoá thì sai khác sẽ là 0,5.
- **Tịnh tiến ảnh vài điểm ảnh**: phần lớn điểm ảnh vẫn nằm trong ô cũ nên vectơ gần như giữ nguyên, đây là lý do HOG
  chịu được dịch nhỏ.

Số chiều trong báo cáo: ảnh 128×128, ô 8×8 (16×16 ô), block 2×2 ô, bước 1 ô, 9 hướng.
15×15 block × 4 ô × 9 bin = **8.100**.

So với HSV: HOG không thấy màu nên không bắt được "dấu vân tay màu" của nhóm chụp, nhưng vẫn có thể học kết cấu nền
nếu nền nằm chung ô với lá.

---

## 4. Logistic regression và softmax

$$z=Wx+b,\quad p_k=\frac{\exp(z_k)}{\sum_j \exp(z_j)}$$

$$L=-\sum_k y_k\log p_k$$

- **x** là vectơ đặc trưng (521 hoặc 8.100 chiều), **W** là ma trận trọng số mỗi lớp một hàng, **b** là bias.
- **z** là logit, chưa phải xác suất, có thể âm và không cộng lại bằng 1.
- **softmax** biến logit thành xác suất: mũ hoá rồi chia cho tổng. Trừ max trước khi mũ là mẹo số học để không tràn,
  không đổi kết quả.
- **L** là cross-entropy. Chỉ số hạng ứng với lớp đúng còn lại, nên L nhỏ khi xác suất của lớp đúng cao. Dự đoán là
  lớp có p lớn nhất.

Vì sao dùng logistic thay vì SVM: mỗi lần dự đoán chỉ là một phép nhân ma trận. Model export ra JSON gồm scaler mean,
scaler scale, coef, intercept, rồi nạp thẳng vào Rust, không cần ONNX runtime hay Python. Bản Rust chạy 1 đến 5 ms
một ảnh.

Một điểm cần nói rõ khi bảo vệ: đây là logistic one-vs-rest huấn luyện bằng SGD với loss log-loss
(alpha = 10⁻⁴, max_iter = 2000), không phải softmax regression huấn luyện bằng L-BFGS. Softmax chỉ dùng lúc suy luận
để đổi điểm số ra xác suất.

Lưu ý về calibration: softmax không bảo đảm xác suất đúng. Model có thể trả 99,9% mà chỉ đúng 41%. Đó là lý do báo
cáo đo thêm ECE.

---

## 5. SVM

$$\min_{w,b}\ \frac{1}{2}\|w\|^{2}+C\sum_i \max\left(0,1-y_i(w^{\top} x_i+b)\right)$$

$$\max_{\alpha}\ \sum_i \alpha_i-\frac{1}{2}\sum_{i,j}\alpha_i\alpha_j y_i y_j K(x_i,x_j)$$

$$\text{s.t.}\ \ 0\le \alpha_i\le C,\quad \sum_i \alpha_i y_i=0$$

$$\text{RBF:}\ \ K(x,z)=\exp\left(-\gamma\|x-z\|^{2}\right)$$

- Dạng gốc tối thiểu hoá **½ · ‖w‖²** (lề càng rộng càng tốt) cộng **hinge loss**. Mẫu nào nằm đúng phía và cách
  lề ít nhất 1 thì không bị phạt; mẫu vi phạm bị phạt tuyến tính theo mức vi phạm.
- **C** là mức phạt. C lớn thì ít mẫu được nằm trong lề, lề hẹp lại, dễ overfit. Lab 6 đo được số vectơ hỗ trợ giảm từ
  53 xuống 14 khi tăng C.
- Dạng đối ngẫu chỉ dùng tích vô hướng **K(x_i, x_j)**, nên đổi K là đổi được sang biên phi tuyến mà không phải viết
  lại thuật toán. RBF là lựa chọn mặc định.
- **γ** điều khiển độ cong. γ lớn thì mỗi điểm chỉ ảnh hưởng lân cận rất gần, biên cong theo từng điểm, dễ overfit.
  γ nhỏ thì biên mượt.

Vì sao báo cáo không dùng SVM cho bản Rust: phải lưu toàn bộ support vector và tính kernel cho từng mẫu, nặng hơn
logistic nhiều lần. SVM được dùng trong pilot để so sánh và nhắc ở phần lý thuyết.

---

## 6. Chia dữ liệu và metric

$$D=\{(x_i,y_i,g_i)\},\quad \text{Train}_g=\{i:g_i\ne g\},\quad \text{Test}_g=\{i:g_i=g\}$$

$$\text{Acc}_g=\frac{1}{|\text{Test}_g|}\sum_{i\in\text{Test}_g}\mathbf{1}[\text{pred}(x_i)=y_i]$$

$$\text{Acc}_{\text{LOGO}}=\frac{\sum_g |\text{Test}_g|\cdot \text{Acc}_g}{N}$$

- **g_i** là mã nhóm chụp của ảnh i. Ở đây lấy prefix tên file, ví dụ BLAST1, BROWNSPOT3. Bộ công khai không có mã
  vườn thật nên đây chỉ là proxy.
- **Grouped split** giữ trọn một nhóm về một phía. Nhờ vậy ảnh augment của cùng ảnh gốc không nằm cả train lẫn test.
- **Acc_LOGO** là trung bình có trọng số theo số mẫu của từng nhóm, tức mỗi vườn lần lượt làm test.

Vì sao phải grouped: random split đưa các bản augment gần trùng vào cả hai phía, nên mô hình chỉ cần nhớ ảnh là đủ.
HOG random 94,10% xuống còn 66,59% khi grouped chính là chênh lệch do rò rỉ này.

$$P_k=\frac{TP_k}{TP_k+FP_k},\quad R_k=\frac{TP_k}{TP_k+FN_k}$$

$$F1_k=\frac{2P_kR_k}{P_k+R_k},\quad \text{Macro-F1}=\frac{1}{K}\sum_k F1_k$$

$$\text{Balanced acc}=\frac{1}{K}\sum_k R_k$$

- **Precision** trả lời: trong số mẫu mô hình gọi là lớp k, bao nhiêu đúng.
- **Recall** trả lời: trong số mẫu thật là lớp k, mô hình bắt được bao nhiêu.
- **F1** là trung bình điều hoà của hai số trên, nên thấp nếu một trong hai thấp.
- **Macro-F1** lấy trung bình F1 của từng lớp với trọng số bằng nhau. Lớp ít mẫu có tiếng nói ngang lớp nhiều mẫu,
  nên đây là số nên báo cáo khi dữ liệu mất cân bằng.
- **Balanced accuracy** là trung bình recall các lớp, cùng ý tưởng với macro-F1 nhưng chỉ nhìn recall.

Vì sao cần cả ba: bộ dữ liệu này lệch lớp (Tungro 1.308, Brown spot 1.600) và một mô hình đoán bừa lớp nhiều nhất
vẫn có accuracy khá cao. Macro-F1 và balanced accuracy phát hiện trường hợp đó.

### 6.1. Confusion matrix

`C[i,j]` đếm số mẫu thật là lớp i bị dự đoán thành lớp j. Đường chéo là đúng. Bảng 9 của báo cáo cho thấy HOG nhận tốt
ba lớp đầu nhưng 554 mẫu Tungro thì chỉ 131 đoán đúng, 191 bị gọi thành đốm nâu. Con số này giải thích vì sao recall
Tungro chỉ 23,6%.

### 6.2. Wilson interval

$$\text{CI}_{\text{Wilson}}=\frac{p+\frac{z^{2}}{2n}\pm z\sqrt{\frac{p(1-p)}{n}+\frac{z^{2}}{4n^{2}}}}{1+\frac{z^{2}}{n}}$$

Với p = accuracy, n = số mẫu test, z = 1,96 cho 95%. Công thức này chính xác hơn khoảng tin cậy thường
`p ± z·sqrt(p(1−p)/n)` khi n nhỏ hoặc p gần 0 hay 1, đúng trường hợp 53 ảnh Việt Nam. Kết quả: HSV 22/53 cho
29,3 đến 54,9%, HOG 15/53 cho 18,0 đến 41,6%. Hai khoảng này chồng nhau nhiều, nên không thể nói mô hình này chắc chắn
hơn mô hình kia trên tập đó.

### 6.3. McNemar

$$\chi^{2}=\frac{(b-c)^{2}}{b+c}$$

Chỉ dùng được khi hai mô hình chạy trên **cùng** một tập test. **b** là số mẫu mô hình 1 đúng còn mô hình 2 sai,
**c** là chiều ngược lại. Mẫu nào cả hai cùng đúng hoặc cùng sai thì không tính, vì không mang thông tin so sánh.
Có hiệu chỉnh liên tục `(|b−c|−1)²/(b+c)` khi mẫu nhỏ.

Kết quả trong báo cáo: grouped có b = 446, c = 0, tức HSV đúng ở 446 ảnh mà HOG sai và không có ảnh nào ngược lại.
Ngoài miền có b = 17, c = 10, p = 0,248, tức chênh lệch không có ý nghĩa thống kê. Cả hai mô hình đều kém như nhau.

### 6.4. ECE

$$\text{ECE}=\sum_{m=1}^{M}\frac{|B_m|}{N}\left|\text{acc}(B_m)-\text{conf}(B_m)\right|$$

Chia confidence thành M khoảng (báo cáo dùng 15). Với mỗi khoảng, so accuracy thực tế với confidence trung bình,
lấy trị tuyệt đối, nhân với tỉ lệ số mẫu trong khoảng, rồi cộng lại. ECE = 0 là calibrated hoàn hảo.

Bảng 13 của báo cáo: HSV trong miền có ECE 0,001 vì confidence 99,95% và accuracy 99,93%. HOG trong miền có ECE 0,328
vì confidence 99,20% nhưng accuracy 66,59%. Ngoài miền, ECE là 0,581 và 0,709. Con số cuối là lý do không được hiện
"99% chắc chắn" cho người dùng.

---

## 7. Domain shift và shortcut learning

$$\varepsilon_T(h)\le \varepsilon_S(h)+\frac{1}{2}d_{\mathcal{H}}(D_S,D_T)+\lambda$$

- **ε_T** là lỗi trên miền đích (ảnh Việt Nam), **ε_S** là lỗi trên miền nguồn (bộ Rice Leaf).
- **d_H** là khoảng cách giữa hai phân phối dữ liệu.
- **λ** là lỗi của bộ phân loại tốt nhất có thể có trên cả hai miền cùng lúc.

Công thức không cho số cụ thể, nó chỉ nói: lỗi ở miền đích không thể nhỏ hơn lỗi ở miền nguồn cộng thêm phần do hai
miền khác nhau. Nếu hai miền khác nhiều thì đằng nào cũng lỗi. Vì vậy báo cáo không chỉ báo accuracy trong miền.

$$A_B=\frac{1}{|D_B|}\sum_p \mathbf{1}[f(x^{B}_{p})=y],\quad A_F=\frac{1}{|D_F|}\sum_p \mathbf{1}[f(x^{F}_{p})=y]$$

Đây là thí nghiệm background-only và foreground-only: chỉ đưa nền cho mô hình, hoặc chỉ đưa lá. Nếu A_B cao hơn hẳn
mức đoán bừa 1/K thì nền đã đủ để đoán lớp.

Báo cáo chưa làm đúng dạng này vì bộ dữ liệu không kèm mask phân đoạn. Thay vào đó dùng bốn probe cắt vùng, cho kết
quả tương đương về ý nghĩa:

| Probe | Cách làm | Accuracy |
|---|---|---|
| border15 | chỉ giữ viền ngoài 15% khung, bỏ trung tâm nơi vết bệnh | 99,93% |
| center50 | chỉ giữ vùng giữa, bỏ khung và nền | 99,63% |
| grid4 | lưới màu 4×4, 96 chiều, không còn chi tiết vết bệnh | 78,92% |
| shuffle | xáo trộn vị trí điểm ảnh, histogram trùng tuyệt đối | 99,93% |

### 7.1. Grad-CAM

$$\alpha_k^{c}=\frac{1}{Z}\sum_{i,j}\frac{\partial y^{c}}{\partial A_{i,j}^{k}},\quad L^{c}=\text{ReLU}\left(\sum_k \alpha_k^{c}A^{k}\right)$$

$$r_{\text{in}}=\frac{\sum_{p\in M_{\text{leaf}}} L^{c}_{p}}{\sum_p L^{c}_{p}}$$

- **A^k** là feature map thứ k của lớp convolution cuối, **y^c** là điểm của lớp c trước softmax.
- **α_k^c** là trung bình gradient, cho biết feature map k quan trọng bao nhiêu cho lớp c.
- **L^c** là tổng có trọng số các feature map, cắt phần âm bằng ReLU. Đây là bản đồ nhiệt.
- **r_in** là tỉ lệ năng lượng nằm trong mask lá. r_in thấp nghĩa là mô hình đang nhìn ra ngoài lá.

Grad-CAM cần CNN có feature map, nên báo cáo chưa chạy. Phần bù hiện tại là bản đồ đóng góp tuyến tính của logistic
trên histogram màu: đóng góp của mỗi điểm ảnh vào logit của lớp dự đoán là `w[c, bin(p)] / σ[bin(p)]`, tính chính xác
chứ không xấp xỉ. Hình 7 cho thấy đóng góp rải đều toàn khung, kể cả viền và nền.

---

## 8. Đọc ba con số chính

| Con số | Nghĩa | Kết luận |
|---|---|---|
| HOG random 94,10% xuống grouped 66,59% | 27,5 điểm chênh lệch | Random split bị rò rỉ ảnh gần trùng |
| HSV grouped 99,93%, chỉ viền vẫn 99,93% | bỏ vết bệnh không mất gì | HSV đang đọc màu và nền của nhóm chụp |
| Ngoài miền 41,51% và 28,30% | giảm 58 và 38 điểm | Mô hình không chuyển được sang ảnh Việt Nam |

Ba con số này trả lời câu hỏi của đề tài theo hướng: accuracy trong miền chưa chứng minh mô hình học bệnh. Nhưng chúng
là tương quan, chưa phải nhân quả. Muốn kết luận nhân quả cần che nền bằng mask phân đoạn, randomize nền, Grad-CAM
trên CNN và dữ liệu từ nhiều vườn thật.

---

## 9. Câu hỏi hội đồng hay hỏi về công thức

**Vì sao dùng 9 hướng mà không phải 8?**

8 hướng là con số ở Lab 6 (mỗi hướng 45°). 9 hướng chia vòng 180° thành 20° một bin, đúng quy ước HOG của Dalal và
Triggs, và không có bin nào trùng với trục toạ độ nên ít nhạy với lệch làm tròn. Cả hai đều dùng được, khác nhau ở độ
mịn.

**Vì sao chuẩn hoá khối phải làm hai lần?**

Lần đầu chia cho độ dài để khử tương phản toàn khối. Bước cắt 0,2 làm vectơ ngắn lại (không còn độ dài 1), nên phải
chia lại lần nữa. Thiếu lần hai thì các khối có cạnh mạnh sẽ có độ dài lớn hơn khối khác, làm mất cân bằng giữa các
khối.

**Vì sao accuracy trong miền không dùng làm kết quả chính?**

Vì tập train và test cùng một phân phối. Nếu phân phối đó có tương quan giả giữa nền và nhãn thì mô hình chỉ cần học
tương quan giả là đạt điểm cao. Kết quả chính phải là grouped split và tập ngoài miền.

**Vì sao HSV lại cao hơn HOG nếu HSV "kém" hơn?**

HSV cao hơn vì trên bộ dữ liệu này, màu là tín hiệu mạnh nhất và cũng là tín hiệu giả. Mô hình học đúng tín hiệu giả
nên điểm cao. Điều đó không nói HSV tốt hơn cho bài toán thật.

**Vì sao không dùng leave-one-orchard-out ngay?**

Vì bộ dữ liệu công khai không có mã vườn. group_id chỉ là prefix tên file, gần với phiên chụp hơn là vườn. Vẫn dùng
được để phát hiện rò rỉ, nhưng không được gọi là cross-orchard. Muốn làm đúng thì phải tự thu 2 đến 3 vườn và gán mã.
