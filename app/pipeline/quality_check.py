import fitz
import cv2
import numpy as np

BLUR_THRESHOLD = 100.0
SKEW_THRESHOLD_DEGREES = 3.0
MIN_CONTRAST = 40.0
MIN_DPI = 150


def get_effective_dpi(page):
    page_width_inches = page.rect.width / 72
    page_height_inches = page.rect.height / 72

    images = page.get_images(full=True)
    if images:
        max_dpi_x = 0
        max_dpi_y = 0
        for img_info in images:
            xref = img_info[0]
            base_image = page.parent.extract_image(xref)
            img_width = base_image["width"]
            img_height = base_image["height"]
            dpi_x = img_width / page_width_inches
            dpi_y = img_height / page_height_inches
            max_dpi_x = max(max_dpi_x, dpi_x)
            max_dpi_y = max(max_dpi_y, dpi_y)
        return int(min(max_dpi_x, max_dpi_y))
    else:
        zoom = 1.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        dpi_x = pix.width / page_width_inches
        dpi_y = pix.height / page_height_inches
        return int(min(dpi_x, dpi_y))


def check_quality(pdf_path):
    """Check quality of all pages in a PDF"""
    doc = fitz.open(pdf_path)
    all_page_results = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]

        dpi = get_effective_dpi(page)

        zoom = 200 / 72
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, colorspace=fitz.csGRAY)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)

        issues = []

        laplacian = cv2.Laplacian(img, cv2.CV_64F)
        blur_score = laplacian.var()
        if blur_score < BLUR_THRESHOLD:
            issues.append("blurry")

        edges = cv2.Canny(img, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 100, minLineLength=100, maxLineGap=10)
        skew_angle = 0.0
        if lines is not None:
            angles = []
            for line in lines:
                coords = line.flatten()
                x1, y1, x2, y2 = coords[0], coords[1], coords[2], coords[3]
                angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                angles.append(angle)
            skew_angle = abs(np.median(angles))
            if skew_angle > 45:
                skew_angle = 90 - skew_angle
        if skew_angle > SKEW_THRESHOLD_DEGREES:
            issues.append("skewed")

        contrast_score = float(np.std(img))
        if contrast_score < MIN_CONTRAST:
            issues.append("low_contrast")

        if dpi < MIN_DPI:
            issues.append("low_dpi")

        quality = "poor" if issues else "good"

        page_result = {
            "page": page_num + 1,
            "quality": quality,
            "issues": issues,
            "details": {
                "blur_score": round(blur_score, 2),
                "skew_angle": round(skew_angle, 2),
                "contrast_score": round(contrast_score, 2),
                "dpi": dpi,
            },
        }
        all_page_results.append(page_result)
    
    doc.close()
    
    # Determine overall quality - poor if any page is poor
    overall_issues = []
    for page_result in all_page_results:
        overall_issues.extend(page_result["issues"])
    
    # Remove duplicates while preserving order
    unique_issues = list(dict.fromkeys(overall_issues))
    overall_quality = "poor" if unique_issues else "good"
    
    return {
        "quality": overall_quality,
        "issues": unique_issues,
        "pages": all_page_results,
        "total_pages": len(all_page_results)
    }
