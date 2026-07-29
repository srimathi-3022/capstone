import boto3
import fitz  # PyMuPDF
from PIL import Image
import io
import os
from app.config import get_settings

# Shared separator constant used across OCR and classification
PAGE_SEPARATOR = "--- PAGE BREAK ---"

# Debug logging flag - set to False to disable debug output
# DEBUG_OCR = True

# def log_debug(message):
#     """Print debug message if debugging is enabled"""
#     if DEBUG_OCR:
#         print(message)

def run_ocr(pdf_path):
    """Extract text from PDF using AWS Textract"""
    settings = get_settings()
    
    # Initialize Textract client
    textract = boto3.client(
        'textract',
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION
    )
    
    all_text = []
    
    try:
    #     log_debug(f"[OCR DEBUG] Starting OCR processing for: {pdf_path}")
    #     log_debug(f"[OCR DEBUG] File exists: {os.path.exists(pdf_path)}")
    #     if os.path.exists(pdf_path):
    #         log_debug(f"[OCR DEBUG] File size: {os.path.getsize(pdf_path)} bytes")
        
        # Convert PDF pages to images
        pdf_doc = fitz.open(pdf_path)
        total_pages = len(pdf_doc)
        
        # log_debug(f"[OCR DEBUG] PDF opened successfully")
        # log_debug(f"[OCR DEBUG] Total pages found: {total_pages}")
        # log_debug(f"[OCR DEBUG] PDF metadata: {pdf_doc.metadata}")
        
        for page_num in range(total_pages):
            # log_debug(f"[OCR DEBUG] Processing page {page_num + 1}/{total_pages}")
            
            page = pdf_doc.load_page(page_num)
            
            # Convert page to image
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better quality
            img_data = pix.tobytes("png")
            
            # log_debug(f"[OCR DEBUG] Page {page_num + 1} image size: {len(img_data)} bytes")
            
            # Send to Textract
            response = textract.detect_document_text(
                Document={'Bytes': img_data}
            )
            
            # Extract text lines
            page_text = []
            for item in response['Blocks']:
                if item['BlockType'] == 'LINE':
                    page_text.append(item['Text'])
            
            page_content = '\n'.join(page_text)
            # log_debug(f"[OCR DEBUG] Page {page_num + 1} extracted {len(page_text)} lines, {len(page_content)} chars")
            # log_debug(f"[OCR DEBUG] Page {page_num + 1} preview: {page_content[:100]}...")
            
            all_text.append(page_content)
        
        pdf_doc.close()
        
        # Join all pages with page separator
        final_text = f'\n\n{PAGE_SEPARATOR}\n\n'.join(all_text)
        
        # log_debug(f"[OCR DEBUG] Final combined text: {len(final_text)} chars")
        # log_debug(f"[OCR DEBUG] Page breaks count: {final_text.count(PAGE_SEPARATOR)}")
        
        return final_text
        
    except Exception as e:
        # log_debug(f"[OCR DEBUG] Error: {str(e)}")
        raise Exception(f"OCR failed: {str(e)}")