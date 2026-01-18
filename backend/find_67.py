import cv2
import numpy as np
import easyocr

class Find_67:
    def __init__(self, use_gpu=False):
        # Initialize once to save memory/time
        self.reader = easyocr.Reader(['en'], gpu=use_gpu)

    def _preprocess(self, img_path):
        img = cv2.imread(img_path)
        if img is None:
            return None
        
        # 1. Scaling logic
        height, width = img.shape[:2]
        if width < 1000:
            img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            
        # 2. Grayscale & Contrast
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        return clahe.apply(gray)

    def get_67_count(self, img_path, min_confidence=0.35):
        """
        Returns the number of '67' instances found in the image.
        """
        processed_img = self._preprocess(img_path)
        if processed_img is None:
            return 0
        
        # allowlist restricts characters to numbers only
        # paragraph=False ensures we count individual instances
        ocr_results = self.reader.readtext(processed_img, 
                                           allowlist='0123456789',
                                           paragraph=True,
                                           x_ths=0.5)
        
        count = 0
        for (_, text, prob) in ocr_results:
            print(f"Detected: '{text}' with confidence {prob:.2f}") # ADD THIS LINE
            if '67' in text and prob >= min_confidence:
                # Count how many times '67' appears in this specific text block
                count += text.count('67')
        
        return count