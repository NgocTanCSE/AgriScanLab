"""Label catalogue for the rice-leaf lab model.

The public Rice Leaf Disease Images dataset (Sethy et al., 2020) has four
disease classes.  `healthy` is kept in the catalogue because Paddy Doctor and
local orchard captures can provide it; the demo HSV model ships with the four
disease classes only.
"""

CLASSES = ["bacterial_blight", "blast", "brown_spot", "tungro"]

DISPLAY_LABELS = {
    "bacterial_blight": "Bệnh bạc lá",
    "blast": "Bệnh đạo ôn",
    "brown_spot": "Bệnh đốm nâu",
    "tungro": "Bệnh vàng lùn",
    "healthy": "Lá khỏe",
    "uncertain": "Không chắc chắn",
}

SCIENTIFIC_NAMES = {
    "bacterial_blight": "Xanthomonas oryzae pv. oryzae",
    "blast": "Magnaporthe oryzae",
    "brown_spot": "Bipolaris oryzae",
    "tungro": "Rice tungro bacilliform virus",
    "healthy": "",
}

RECOMMENDATIONS = {
    "bacterial_blight": (
        "Cắt bỏ lá bệnh, hạn chế bón đạm, giữ ruộng thoát nước; "
        "dùng giống kháng và luân canh. Tham khảo cán bộ bảo vệ thực vật địa phương."
    ),
    "blast": (
        "Giảm đạm, tăng kali, giữ mặt ruộng ẩm hợp lý; "
        "phun thuốc theo khuyến cáo khi bệnh mới chớm lan."
    ),
    "brown_spot": (
        "Bón cân đối NPK, bổ sung silic/kali, vệ sinh đồng ruộng; "
        "tránh để ruộng quá khô hoặc thiếu dinh dưỡng."
    ),
    "tungro": (
        "Diệt rầy xanh là mấu chốt; nhổ bỏ cây bệnh, dùng giống kháng, "
        "điều chỉnh thời vụ để né cao điểm rầy."
    ),
    "healthy": "Cây khỏe, không cần điều trị. Tiếp tục theo dõi định kỳ.",
    "uncertain": "Ảnh chưa đủ rõ. Chụp lại cận cảnh vết bệnh hoặc hỏi chuyên gia.",
}

SEVERITY_BY_LABEL = {
    "bacterial_blight": "danger",
    "blast": "danger",
    "brown_spot": "warning",
    "tungro": "danger",
    "healthy": "healthy",
    "uncertain": "warning",
}
