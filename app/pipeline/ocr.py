import boto3
import fitz  # PyMuPDF
from PIL import Image
import io
from app.config import get_settings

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
        # Convert PDF pages to images
        pdf_doc = fitz.open(pdf_path)
        
        for page_num in range(len(pdf_doc)):
            page = pdf_doc.load_page(page_num)
            
            # Convert page to image
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better quality
            img_data = pix.tobytes("png")
            
            # Send to Textract
            response = textract.detect_document_text(
                Document={'Bytes': img_data}
            )
            
            # Extract text lines
            page_text = []
            for item in response['Blocks']:
                if item['BlockType'] == 'LINE':
                    page_text.append(item['Text'])
            
            all_text.append('\n'.join(page_text))
        
        pdf_doc.close()
        
        # Join all pages with page separator
        final_text = '\n\n--- PAGE BREAK ---\n\n'.join(all_text)
        return final_text
        
    except Exception as e:
        raise Exception(f"OCR failed: {str(e)}")