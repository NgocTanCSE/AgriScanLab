//! Image decoding and the two classical feature extractors, ported from
//! `lab_ml/features.py` (OpenCV 5 semantics).
//!
//! Everything here is deliberately explicit: HSV conversion, histogram
//! binning, grayscale coefficients and Sobel are the exact integer/float
//! recipes OpenCV uses, and `INTER_AREA` resize follows OpenCV 5's coefficient
//! layout (fractional area coverage when downscaling, the "area" bilinear
//! variant when upscaling). The parity tests compare these vectors against the
//! Python extractor to < 1e-4 mean absolute error.

use std::f32::consts::PI;
use std::sync::OnceLock;

use base64::engine::general_purpose::{STANDARD, STANDARD_NO_PAD};
use base64::Engine as _;
use image::{DynamicImage, ImageFormat, ImageReader};

pub const HSV_SIZE: usize = 128;
pub const HOG_SIZE: usize = 128;
pub const HSV_DIMS: usize = 521; // 8*8*8 histogram + 9 colour moments
pub const HOG_DIMS: usize = 8100; // 15*15 blocks * 4 cells * 9 bins
pub const MAX_IMAGE_BYTES: usize = 10 * 1024 * 1024;

const HOG_CELLS: usize = 16;
const HOG_BINS: usize = 9;
const HOG_EPS: f32 = 1e-8;

/// Decoded image in RGB channel order (the Python reference works in BGR; the
/// conversion helpers below account for the swap, which keeps decoding simple).
#[derive(Debug, Clone)]
pub struct Rgb {
    pub width: usize,
    pub height: usize,
    /// Row-major RGB bytes, `width * height * 3` long.
    pub data: Vec<u8>,
}

impl Rgb {
    pub fn from_raw(width: usize, height: usize, data: Vec<u8>) -> Result<Self, ImageDataError> {
        if width == 0 || height == 0 || data.len() != width * height * 3 {
            return Err(ImageDataError::Invalid);
        }
        Ok(Self {
            width,
            height,
            data,
        })
    }

    pub fn from_dynamic(image: DynamicImage) -> Self {
        let rgb = image.to_rgb8();
        let (width, height) = (rgb.width() as usize, rgb.height() as usize);
        Self {
            width,
            height,
            data: rgb.into_raw(),
        }
    }
}

#[derive(Debug, thiserror::Error, PartialEq, Eq)]
pub enum ImageDataError {
    #[error("Thiếu dữ liệu ảnh.")]
    Missing,
    #[error("Dữ liệu ảnh không hợp lệ.")]
    Invalid,
    #[error("Ảnh vượt quá 10MB.")]
    TooLarge,
}

/// Split a `data:image/...;base64,...` URL or a raw base64 string into decoded
/// bytes plus the file extension used for uploads (`jpg`, `png`, `webp`).
pub fn parse_image_payload(input: &str) -> Result<(Vec<u8>, String), ImageDataError> {
    let input = input.trim();
    if input.is_empty() {
        return Err(ImageDataError::Missing);
    }

    let (payload, ext) = if input
        .get(..5)
        .is_some_and(|prefix| prefix.eq_ignore_ascii_case("data:"))
    {
        let rest = &input[5..];
        let (meta, payload) = rest.split_once(',').ok_or(ImageDataError::Invalid)?;
        let meta_lower = meta.to_ascii_lowercase();
        let Some(mime) = meta_lower.strip_suffix(";base64") else {
            return Err(ImageDataError::Invalid);
        };
        let subtype = mime
            .strip_prefix("image/")
            .ok_or(ImageDataError::Invalid)?
            .split(';')
            .next()
            .unwrap_or("")
            .trim();
        let ext = normalize_extension(subtype);
        (payload, ext)
    } else {
        (input, "jpg".to_string())
    };

    // Python's b64decode(validate=False) ignores whitespace; do the same.
    let clean: String = payload
        .chars()
        .filter(|c| !c.is_ascii_whitespace())
        .collect();
    if clean.is_empty() {
        return Err(ImageDataError::Invalid);
    }
    let bytes = STANDARD
        .decode(&clean)
        .or_else(|_| STANDARD_NO_PAD.decode(&clean))
        .map_err(|_| ImageDataError::Invalid)?;
    if bytes.is_empty() {
        return Err(ImageDataError::Invalid);
    }
    if bytes.len() > MAX_IMAGE_BYTES {
        return Err(ImageDataError::TooLarge);
    }
    Ok((bytes, ext))
}

fn normalize_extension(subtype: &str) -> String {
    let subtype = subtype
        .split('+')
        .next()
        .unwrap_or("")
        .trim()
        .trim_start_matches('.')
        .to_ascii_lowercase();
    match subtype.as_str() {
        "jpg" | "jpeg" => "jpg".to_string(),
        "png" => "png".to_string(),
        "webp" => "webp".to_string(),
        _ => "jpg".to_string(),
    }
}

/// Decode a data URL / raw base64 image into RGB, capping dimensions so a
/// decompression bomb cannot exhaust memory.
pub fn decode_image_data(input: &str) -> Result<Rgb, ImageDataError> {
    let (bytes, _ext) = parse_image_payload(input)?;
    decode_image_bytes(&bytes)
}

pub fn decode_image_bytes(bytes: &[u8]) -> Result<Rgb, ImageDataError> {
    let format = image::guess_format(bytes).map_err(|_| ImageDataError::Invalid)?;
    if !matches!(
        format,
        ImageFormat::Jpeg
            | ImageFormat::Png
            | ImageFormat::WebP
            | ImageFormat::Bmp
            | ImageFormat::Gif
    ) {
        return Err(ImageDataError::Invalid);
    }

    let mut reader = ImageReader::new(std::io::Cursor::new(bytes));
    reader.set_format(format);
    let mut limits = image::Limits::default();
    limits.max_image_width = Some(10_000);
    limits.max_image_height = Some(10_000);
    reader.limits(limits);
    let image = reader.decode().map_err(|_| ImageDataError::Invalid)?;
    Ok(Rgb::from_dynamic(image))
}

// ---------------------------------------------------------------------------
// Resize (OpenCV INTER_AREA)
// ---------------------------------------------------------------------------

/// Per-destination-pixel source taps: `(source_index, weight)`.
fn axis_taps(src: usize, dst: usize) -> Vec<Vec<(usize, f32)>> {
    let scale = src as f64 / dst as f64;
    let mut taps = Vec::with_capacity(dst);

    if scale >= 1.0 {
        // True area averaging: each destination pixel covers `scale` source
        // pixels; split the overlap fractionally.
        for d in 0..dst {
            let start = d as f64 * scale;
            let end = ((d + 1) as f64 * scale).min(src as f64);
            let cell = (end - start).max(f64::EPSILON);
            let s0 = start.floor() as usize;
            let s1 = (end.ceil() as usize).min(src);
            let mut row = Vec::with_capacity(2);
            for s in s0..s1 {
                let overlap = end.min((s + 1) as f64) - start.max(s as f64);
                if overlap > 1e-9 {
                    row.push((s, (overlap / cell) as f32));
                }
            }
            if row.is_empty() {
                row.push((s0.min(src - 1), 1.0));
            }
            taps.push(row);
        }
    } else {
        // OpenCV's area mode when zooming in: `sx = floor(dx*scale)`, and the
        // fractional part is derived from the right edge of the source cell.
        let inv = 1.0 / scale; // dst / src
        for d in 0..dst {
            let mut sx = (d as f64 * scale).floor() as usize;
            let mut fx = (d as f64 + 1.0) - (sx as f64 + 1.0) * inv;
            fx = if fx <= 0.0 { 0.0 } else { fx - fx.floor() };
            if sx >= src - 1 {
                sx = src - 1;
                fx = 0.0;
            }
            let sx1 = (sx + 1).min(src - 1);
            taps.push(vec![(sx, (1.0 - fx) as f32), (sx1, fx as f32)]);
        }
    }

    taps
}

fn round_u8(value: f32) -> u8 {
    (value + 0.5).floor().clamp(0.0, 255.0) as u8
}

pub fn resize_area(src: &Rgb, size: usize) -> Rgb {
    if src.width == size && src.height == size {
        return src.clone();
    }

    let xtaps = axis_taps(src.width, size);
    let ytaps = axis_taps(src.height, size);
    let src_stride = src.width * 3;
    let dst_stride = size * 3;

    // Horizontal pass into f32 (height x size x 3).
    let mut tmp = vec![0f32; src.height * dst_stride];
    for y in 0..src.height {
        let row = &src.data[y * src_stride..(y + 1) * src_stride];
        for (x, taps) in xtaps.iter().enumerate() {
            let mut acc = [0f32; 3];
            for &(sx, weight) in taps {
                let base = sx * 3;
                acc[0] += row[base] as f32 * weight;
                acc[1] += row[base + 1] as f32 * weight;
                acc[2] += row[base + 2] as f32 * weight;
            }
            let out = y * dst_stride + x * 3;
            tmp[out..out + 3].copy_from_slice(&acc);
        }
    }

    // Vertical pass, rounding once at the end.
    let mut out = vec![0u8; size * dst_stride];
    for (y, taps) in ytaps.iter().enumerate() {
        let mut acc = vec![0f32; dst_stride];
        for &(sy, weight) in taps {
            let row = &tmp[sy * dst_stride..(sy + 1) * dst_stride];
            for (slot, value) in acc.iter_mut().zip(row) {
                *slot += value * weight;
            }
        }
        let out_row = &mut out[y * dst_stride..(y + 1) * dst_stride];
        for (slot, value) in out_row.iter_mut().zip(&acc) {
            *slot = round_u8(*value);
        }
    }

    Rgb {
        width: size,
        height: size,
        data: out,
    }
}

// ---------------------------------------------------------------------------
// OpenCV integer HSV
// ---------------------------------------------------------------------------

struct HsvTables {
    /// `sdiv[i] = round((255 << 12) / i)`
    sdiv: [i32; 256],
    /// `hdiv[i] = round((180 << 12) / (6 * i))`
    hdiv: [i32; 256],
}

fn hsv_tables() -> &'static HsvTables {
    static TABLES: OnceLock<HsvTables> = OnceLock::new();
    TABLES.get_or_init(|| {
        let mut tables = HsvTables {
            sdiv: [0; 256],
            hdiv: [0; 256],
        };
        for i in 1..256 {
            let i_f = i as f64;
            tables.sdiv[i] = ((255u32 << 12) as f64 / i_f).round() as i32;
            tables.hdiv[i] = ((180u32 << 12) as f64 / (6.0 * i_f)).round() as i32;
        }
        tables
    })
}

/// `cv2.cvtColor(BGR2HSV)` on uint8, including its fixed-point rounding.
fn rgb_to_hsv(r: u8, g: u8, b: u8) -> (u8, u8, u8) {
    let tables = hsv_tables();
    let v = (r.max(g).max(b)) as i32;
    let vmin = (r.min(g).min(b)) as i32;
    let diff = v - vmin;

    let s = if v == 0 {
        0
    } else {
        (diff * tables.sdiv[v as usize] + 2048) >> 12
    };

    let mut h = if v == r as i32 {
        g as i32 - b as i32
    } else if v == g as i32 {
        b as i32 - r as i32 + 2 * diff
    } else {
        r as i32 - g as i32 + 4 * diff
    };
    h = (h * tables.hdiv[diff as usize] + 2048) >> 12;
    if h < 0 {
        h += 180;
    }

    (h.clamp(0, 255) as u8, s.clamp(0, 255) as u8, v as u8)
}

fn build_hsv_histogram(image: &Rgb) -> (Vec<f32>, f32) {
    let mut hist = vec![0f32; 512];
    let mut total = 0f32;
    for px in image.data.as_chunks::<3>().0 {
        let (r, g, b) = (px[0], px[1], px[2]);
        let (h, s, v) = rgb_to_hsv(r, g, b);
        // cv2.calcHist uses [0, 180) for H: H == 180 is outside the range and
        // is dropped from the histogram (it is a rare rounding artefact).
        if h >= 180 {
            continue;
        }
        let hb = ((h as usize) * 8 / 180).min(7);
        let sb = (s as usize) >> 5;
        let vb = (v as usize) >> 5;
        hist[(hb * 8 + sb) * 8 + vb] += 1.0;
        total += 1.0;
    }
    (hist, total)
}

/// NumPy's pairwise float32 summation (`PW_BLOCKSIZE = 128`). Matching the
/// accumulation order keeps the colour moments within ~1e-6 of the Python
/// extractor instead of drifting on large cubic values (~1e5).
fn pairwise_sum_f32(values: &[f32]) -> f32 {
    const BLOCK_SIZE: usize = 128;
    let n = values.len();
    if n < 8 {
        let mut result = -0.0f32;
        for value in values {
            result += *value;
        }
        return result;
    }
    if n <= BLOCK_SIZE {
        let mut r = [0f32; 8];
        r.copy_from_slice(&values[..8]);
        let mut i = 8;
        let limit = n - (n % 8);
        while i < limit {
            for j in 0..8 {
                r[j] += values[i + j];
            }
            i += 8;
        }
        let mut result = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]));
        while i < n {
            result += values[i];
            i += 1;
        }
        return result;
    }
    let mut n2 = n / 2;
    n2 -= n2 % 8;
    pairwise_sum_f32(&values[..n2]) + pairwise_sum_f32(&values[n2..])
}

/// 8x8x8 HSV histogram (L1-normalised) + 9 BGR colour moments = 521 dims.
pub fn hsv_features(img: &Rgb) -> Vec<f32> {
    let resized = resize_area(img, HSV_SIZE);
    let (mut hist, total) = build_hsv_histogram(&resized);
    if total > 0.0 {
        for value in &mut hist {
            *value /= total;
        }
    }

    let mut features = Vec::with_capacity(HSV_DIMS);
    features.extend_from_slice(&hist);

    // OpenCV's BGR channel order: B, G, R. Moments are mean, std, skew, all in
    // float32 with NumPy's pairwise summation to mirror lab_ml/features.py.
    let pixel_count = (HSV_SIZE * HSV_SIZE) as f32;
    let mut channel = vec![0f32; HSV_SIZE * HSV_SIZE];
    for channel_index in 0..3usize {
        for (slot, px) in channel.iter_mut().zip(resized.data.as_chunks::<3>().0) {
            *slot = match channel_index {
                0 => px[2] as f32, // B
                1 => px[1] as f32, // G
                _ => px[0] as f32, // R
            };
        }

        let mean = pairwise_sum_f32(&channel) / pixel_count;

        let mut squared = vec![0f32; channel.len()];
        let mut cubed = vec![0f32; channel.len()];
        for (index, value) in channel.iter().enumerate() {
            let delta = *value - mean;
            squared[index] = delta * delta;
            // NumPy evaluates float32 ** 3 through float64 and only then casts
            // back to float32; doing the same keeps the cubic moment stable.
            let delta64 = delta as f64;
            cubed[index] = (delta64 * delta64 * delta64) as f32;
        }
        let variance = pairwise_sum_f32(&squared) / pixel_count;
        let skew = pairwise_sum_f32(&cubed) / pixel_count;

        features.push(mean);
        features.push(variance.max(0.0).sqrt());
        features.push(skew);
    }

    debug_assert_eq!(features.len(), HSV_DIMS);
    features
}

// ---------------------------------------------------------------------------
// HOG
// ---------------------------------------------------------------------------

/// OpenCV BGR2GRAY uses 15-bit fixed point coefficients and descale rounding.
fn grayscale(image: &Rgb) -> Vec<f32> {
    image
        .data
        .as_chunks::<3>()
        .0
        .iter()
        .map(|px| {
            let (r, g, b) = (px[0] as i32, px[1] as i32, px[2] as i32);
            let y = (r * 9798 + g * 19235 + b * 3735 + (1 << 14)) >> 15;
            y as f32
        })
        .collect()
}

fn reflect101(mut index: isize, len: usize) -> usize {
    if len <= 1 {
        return 0;
    }
    let n = len as isize;
    while index < 0 || index >= n {
        index = if index < 0 { -index } else { 2 * n - 2 - index };
    }
    index as usize
}

/// 3x3 Sobel with BORDER_REFLECT_101, matching `cv2.Sobel(..., ksize=3)`.
fn sobel(gray: &[f32], size: usize) -> (Vec<f32>, Vec<f32>) {
    let mut gx = vec![0f32; size * size];
    let mut gy = vec![0f32; size * size];
    for y in 0..size {
        let ym = reflect101(y as isize - 1, size);
        let yp = reflect101(y as isize + 1, size);
        for x in 0..size {
            let xm = reflect101(x as isize - 1, size);
            let xp = reflect101(x as isize + 1, size);
            let at = |xx: usize, yy: usize| gray[yy * size + xx];
            gx[y * size + x] = (at(xp, ym) - at(xm, ym))
                + 2.0 * (at(xp, y) - at(xm, y))
                + (at(xp, yp) - at(xm, yp));
            gy[y * size + x] = (at(xm, yp) - at(xm, ym))
                + 2.0 * (at(x, yp) - at(x, ym))
                + (at(xp, yp) - at(xp, ym));
        }
    }
    (gx, gy)
}

/// HOG: 16x16 cells of 8x8 px, 2x2 blocks, stride 1, 9 unsigned bins = 8100.
pub fn hog_features(img: &Rgb) -> Vec<f32> {
    let resized = resize_area(img, HOG_SIZE);
    let gray = grayscale(&resized);
    let (gx, gy) = sobel(&gray, HOG_SIZE);

    let cell_px = HOG_SIZE / HOG_CELLS;
    let mut hist = vec![0f32; HOG_CELLS * HOG_CELLS * HOG_BINS];

    for cy in 0..HOG_CELLS {
        let y0 = cy * cell_px;
        for cx in 0..HOG_CELLS {
            let x0 = cx * cell_px;
            let base = (cy * HOG_CELLS + cx) * HOG_BINS;
            for y in y0..y0 + cell_px {
                for x in x0..x0 + cell_px {
                    let index = y * HOG_SIZE + x;
                    let mag = (gx[index] * gx[index] + gy[index] * gy[index]).sqrt();
                    let angle = gy[index].atan2(gx[index]).rem_euclid(PI);
                    let bin = ((angle / PI * HOG_BINS as f32) as usize).min(HOG_BINS - 1);
                    hist[base + bin] += mag;
                }
            }
        }
    }

    let mut out = Vec::with_capacity(HOG_DIMS);
    let mut block = [0f32; 4 * HOG_BINS];
    for by in 0..HOG_CELLS - 1 {
        for bx in 0..HOG_CELLS - 1 {
            for (slot, (yy, xx)) in [(by, bx), (by, bx + 1), (by + 1, bx), (by + 1, bx + 1)]
                .into_iter()
                .enumerate()
            {
                let base = (yy * HOG_CELLS + xx) * HOG_BINS;
                block[slot * HOG_BINS..(slot + 1) * HOG_BINS]
                    .copy_from_slice(&hist[base..base + HOG_BINS]);
            }
            let norm = block.iter().map(|v| v * v).sum::<f32>().sqrt() + HOG_EPS;
            for value in &mut block {
                *value /= norm;
            }
            for value in &mut block {
                *value = value.min(0.2);
            }
            let norm = block.iter().map(|v| v * v).sum::<f32>().sqrt() + HOG_EPS;
            out.extend(block.iter().map(|value| value / norm));
        }
    }

    debug_assert_eq!(out.len(), HOG_DIMS);
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hsv_dims() {
        let img = Rgb::from_raw(8, 8, vec![90; 8 * 8 * 3]).unwrap();
        assert_eq!(hsv_features(&img).len(), HSV_DIMS);
    }

    #[test]
    fn hog_dims() {
        let img = Rgb::from_raw(16, 16, vec![120; 16 * 16 * 3]).unwrap();
        assert_eq!(hog_features(&img).len(), HOG_DIMS);
    }

    #[test]
    fn resize_identity() {
        let img = Rgb::from_raw(4, 4, (0..48).collect()).unwrap();
        let out = resize_area(&img, 4);
        assert_eq!(out.data, img.data);
    }

    #[test]
    fn data_url_parsing() {
        // "hello" as base64
        let (bytes, ext) = parse_image_payload("data:image/jpeg;base64,aGVsbG8=").unwrap();
        assert_eq!(bytes, b"hello");
        assert_eq!(ext, "jpg");
        let (bytes, ext) = parse_image_payload("aGVsbG8=").unwrap();
        assert_eq!(bytes, b"hello");
        assert_eq!(ext, "jpg");
        assert_eq!(parse_image_payload(""), Err(ImageDataError::Missing));
    }
}
