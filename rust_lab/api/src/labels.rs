//! Static label catalogue copied from `lab_ml/labels.py`.
//!
//! Models normally carry their own display labels / scientific names /
//! recommendations / severity. These values are the fallback for classes that
//! a model file does not describe, and for the `healthy` / `uncertain` labels
//! that never appear in the four-class demo model.

pub fn display_label(slug: &str) -> &'static str {
    match slug {
        "bacterial_blight" => "Bệnh bạc lá",
        "blast" => "Bệnh đạo ôn",
        "brown_spot" => "Bệnh đốm nâu",
        "tungro" => "Bệnh vàng lùn",
        "healthy" => "Lá khỏe",
        "uncertain" => "Không chắc chắn",
        _ => "",
    }
}

pub fn scientific_name(slug: &str) -> &'static str {
    match slug {
        "bacterial_blight" => "Xanthomonas oryzae pv. oryzae",
        "blast" => "Magnaporthe oryzae",
        "brown_spot" => "Bipolaris oryzae",
        "tungro" => "Rice tungro bacilliform virus",
        _ => "",
    }
}

pub fn recommendation(slug: &str) -> &'static str {
    match slug {
        "bacterial_blight" => {
            "Cắt bỏ lá bệnh, hạn chế bón đạm, giữ ruộng thoát nước; dùng giống kháng và luân canh. Tham khảo cán bộ bảo vệ thực vật địa phương."
        }
        "blast" => {
            "Giảm đạm, tăng kali, giữ mặt ruộng ẩm hợp lý; phun thuốc theo khuyến cáo khi bệnh mới chớm lan."
        }
        "brown_spot" => {
            "Bón cân đối NPK, bổ sung silic/kali, vệ sinh đồng ruộng; tránh để ruộng quá khô hoặc thiếu dinh dưỡng."
        }
        "tungro" => {
            "Diệt rầy xanh là mấu chốt; nhổ bỏ cây bệnh, dùng giống kháng, điều chỉnh thời vụ để né cao điểm rầy."
        }
        "healthy" => "Cây khỏe, không cần điều trị. Tiếp tục theo dõi định kỳ.",
        "uncertain" => "Ảnh chưa đủ rõ. Chụp lại cận cảnh vết bệnh hoặc hỏi chuyên gia.",
        _ => "",
    }
}

pub fn severity(slug: &str) -> &'static str {
    match slug {
        "bacterial_blight" | "blast" | "tungro" => "danger",
        "brown_spot" | "uncertain" => "warning",
        "healthy" => "healthy",
        _ => "warning",
    }
}

/// Display name for the crop pill, same mapping as the Python model service.
/// Unknown crops fall back to the slug itself so new crops stay readable.
pub fn crop_label(crop: &str) -> String {
    match crop {
        "rice" => "Lúa".to_string(),
        "durian" => "Sầu riêng".to_string(),
        "tomato" => "Cà chua".to_string(),
        "maize" => "Ngô".to_string(),
        "" => "Cây trồng".to_string(),
        other => other.to_string(),
    }
}
