from find_67 import Find_67
import cv2


detector = Find_67(use_gpu=False)
while True:
    file_path = input("file path: ")
    img = cv2.imread(file_path)
    if img is None:
        break
    if file_path == "exit":
        break
    
    print(detector.get_67_count(file_path))  # Example usage

