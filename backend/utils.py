import os
from PIL import Image, ExifTags
from pillow_heif import register_heif_opener
from moviepy.editor import VideoFileClip 

# Enable HEIC support globally
register_heif_opener()

def calculate_score(count):
    if count == 0: return 0
    if count == 1: return 100
    return 400 * (2 ** (count - 2))

def normalize_image(filepath):
    """Converts HEIC to JPG and handles normalization."""
    filename, ext = os.path.splitext(filepath)
    if ext.lower() in ['.heic', '.heif']:
        img = Image.open(filepath)
        new_path = f"{filename}.jpg"
        img = img.convert("RGB")
        img.save(new_path, "JPEG")
        os.remove(filepath)
        return new_path
    return filepath

# --- GPS HELPERS ---
def get_decimal_from_dms(dms, ref):
    degrees = dms[0]
    minutes = dms[1]
    seconds = dms[2]
    
    decimal = degrees + (minutes / 60.0) + (seconds / 3600.0)
    
    if ref in ['S', 'W']:
        decimal = -decimal
    return decimal

def get_image_coordinates(filepath):
    try:
        img = Image.open(filepath)
        exif_data = img._getexif()
        
        if not exif_data: return None

        gps_info = {}
        for tag, value in exif_data.items():
            decoded = ExifTags.TAGS.get(tag, tag)
            if decoded == 'GPSInfo':
                gps_info = value
                break
        
        if not gps_info: return None

        lat_ref = gps_info.get(1)
        lat_dms = gps_info.get(2)
        lon_ref = gps_info.get(3)
        lon_dms = gps_info.get(4)

        if lat_ref and lat_dms and lon_ref and lon_dms:
            lat = get_decimal_from_dms(lat_dms, lat_ref)
            lon = get_decimal_from_dms(lon_dms, lon_ref)
            return (lat, lon)
            
    except Exception as e:
        print(f"GPS Extract Error: {e}")
        return None
    
    return None

def convert_mov_to_mp4(input_path):
    """
    Converts a .mov file to .mp4 using moviepy.
    """
    # Create new output path
    output_path = os.path.splitext(input_path)[0] + ".mp4"
    
    try:
        # Load the video
        clip = VideoFileClip(input_path)
        
        # Write to mp4
        clip.write_videofile(
            output_path, 
            codec="libx264", 
            audio_codec="aac", 
            preset="ultrafast",
            verbose=False,
            logger=None
        )
        
        clip.close()
        return output_path
    except Exception as e:
        print(f"Video Conversion Failed: {e}")
        return None