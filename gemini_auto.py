
import os
import time
import shutil
import pickle
import requests
from PIL import Image
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager

# Threading for parallel processing
import threading
import queue

# AI Logo Removal imports
from diffusers import AutoPipelineForInpainting
import torch

# Google API imports
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# --- Configuration ---
INPUT_DIR = os.path.abspath("cutts_cleaned")
OUTPUT_BASE_DIR = os.path.abspath("output")
TEMP_DOWNLOAD_DIR = os.path.abspath("temp_downloads")
GEMINI_URL = "https://gemini.google.com/app"

# Google Configuration
SPREADSHEET_ID = "1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik"
DRIVE_FOLDER_ID = "13H45x7myAyW5Jc0sqXbWO8cH6vlenRj4"
SCOPES = [
    'https://www.googleapis.com/auth/drive.file',
    'https://www.googleapis.com/auth/spreadsheets'
]

# Sheet column configuration (0-indexed)
# Based on actual sheet structure: NO | OLD_IMAGE | prompt_1_v1...prompt_3_v3 | Name | Description | tags...
SHEET_NAME = "Sheet1"
COL_NO = 0                   # Column A - Row number
COL_OLD_IMAGE = 1            # Column B - OLD_IMAGE description/link (NEVER modified)
COL_NEW_IMAGES_START = 2     # Column C - prompt_1_v1 (start of 9 new images)
COL_PRODUCT_NAME = 11        # Column L - "Name"
COL_DESCRIPTION = 12         # Column M - "Description"

VARIATIONS_PER_PROMPT = 3  # Generate 3 variations for each prompt

# Use sheet as source of truth instead of local files
USE_SHEET_AS_SOURCE = True

PROMPTS = [
    """
ROLE: Premium e-commerce product photographer and art director.

OUTPUT FORMAT (MANDATORY):
Final image MUST be a perfect square (1:1 aspect ratio).
If the input image is not square, reframe and extend the background naturally.
Do NOT crop, stretch, or distort the product to achieve the square format.

SOURCE IMAGE RULE:
Use the input image ONLY as strict reference for the wall art product.
Ignore the original background completely.
Do NOT replicate or edit the original scene.

STRICT PRODUCT LOCK (NON-NEGOTIABLE):
The wall art must remain EXACTLY the same as the input product.
Do NOT rebuild, redraw, re-create, re-generate, or reinterpret the product.
Do NOT change proportions, dimensions, aspect ratio, silhouette, thickness, cut details, spacing, symmetry, or geometry.
No warping, stretching, widening, compressing, bending, or reshaping.
The product must remain 1:1 identical. Construct the environment around it only.

SCENE:
Generate a completely new premium modern home interior.
The wall art is the HERO of the image and the single dominant focal point.
Centered or near-centered placement with clear visual hierarchy.
Background elements must be minimal and non-competitive.

MOUNTING / DEPTH / SHADOW:
Subtle floating effect from the wall.
Soft, realistic contact shadow behind the product.
No harsh shadows or artificial glow.

LOGO / TEXT RULE (CRITICAL):
Do NOT generate any logos, brand marks, signatures, watermarks, labels, or text anywhere in the image.
No logos at the bottom, corners, or background.

QUALITY:
Straight-on camera, minimal perspective distortion.
Photorealistic, high-resolution, clean edges.
E-commerce ready.

""",
    """
ROLE: Premium commercial e-commerce photographer.

OUTPUT FORMAT (MANDATORY):
Final image MUST be a perfect square (1:1 aspect ratio).
If the input image is not square, expand the background naturally.
Do NOT crop or distort the product.

SOURCE IMAGE RULE:
Use the input image ONLY as strict reference for the wall art product.
Ignore the original background and all non-product elements.
Do NOT recreate the input scene.

STRICT PRODUCT LOCK (NON-NEGOTIABLE):
The wall art must remain EXACTLY the same as the input product.
Do NOT rebuild, redraw, re-create, re-generate, or reinterpret the product.
Do NOT change proportions, dimensions, aspect ratio, silhouette, thickness, cut details, spacing, symmetry, or geometry.
No warping, stretching, widening, compressing, bending, mirroring, or reshaping.
The product must remain 1:1 identical. Build the scene around it only.

SCENE:
Generate a completely new modern professional office interior.
The wall art is the HERO of the image and the clear focal point.
Product-first composition with minimal, non-distracting office context.

MOUNTING / DEPTH / SHADOW:
Slight floating effect from the wall.
Soft, realistic shadow consistent with lighting direction.

LOGO / TEXT RULE (CRITICAL):
Do NOT generate any logos, brand marks, signatures, watermarks, labels, or text anywhere in the image.
No logos at the bottom, corners, walls, or background.

QUALITY:
Straight-on composition.
Clean commercial lighting.
Ultra-sharp, photorealistic, e-commerce ready.

""",
    """
ROLE: High-end studio product photographer for e-commerce catalogs.

OUTPUT FORMAT (MANDATORY):
Final image MUST be a perfect square (1:1 aspect ratio).
If the input image is not square, extend the background evenly.
Do NOT crop, stretch, or distort the product.

SOURCE IMAGE RULE:
Use the input image ONLY as strict reference for the wall art product.
Ignore the original background completely.
Do NOT copy or rebuild the input image.

STRICT PRODUCT LOCK (NON-NEGOTIABLE):
The wall art must remain EXACTLY the same as the input product.
Do NOT rebuild, redraw, re-create, re-generate, or reinterpret the product.
Do NOT change proportions, dimensions, aspect ratio, silhouette, thickness, cut details, spacing, symmetry, or geometry.
No warping, stretching, widening, compressing, bending, or reshaping.
The product must remain 1:1 identical. Construct everything around it only.

COMPOSITION:
The wall art is the ONLY hero element.
Perfectly centered in the square frame.
Tight framing with low margins (near edge-to-edge without cropping).

BACKGROUND:
Flat background only.
Solid color or subtle minimal pattern.
No depth, no environment, no perspective.

DEPTH / SHADOW:
Subtle floating effect.
Soft, realistic shadow with natural falloff.

LOGO / TEXT RULE (CRITICAL):
Do NOT generate any logos, brand marks, signatures, watermarks, labels, or text anywhere in the image.
No logos at the bottom or anywhere else.

QUALITY:
Ultra-clean edges.
Photorealistic, high-resolution.
Premium e-commerce catalog quality.

"""
]

# --- Google API Functions ---

def get_google_credentials():
    """Authenticate and return Google API credentials."""
    creds = None
    token_file = 'token.pickle'
    
    if os.path.exists(token_file):
        with open(token_file, 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                raise FileNotFoundError(
                    "credentials.json not found! Please follow SETUP_GOOGLE_API.md to set up Google API credentials."
                )
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(token_file, 'wb') as token:
            pickle.dump(creds, token)
    
    return creds

def get_all_products_from_sheet():
    """Read all products from the Google Sheet that need processing.
    
    Returns a list of dicts with: row_number, name, old_image_path, no
    """
    creds = get_google_credentials()
    service = build('sheets', 'v4', credentials=creds)
    
    # Read all data from the sheet
    range_name = f"{SHEET_NAME}!A:M"
    result = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=range_name
    ).execute()
    
    values = result.get('values', [])
    products = []
    
    for idx, row in enumerate(values[1:], start=2):  # Skip header row, start at row 2
        if len(row) > COL_PRODUCT_NAME:
            product_name = row[COL_PRODUCT_NAME] if COL_PRODUCT_NAME < len(row) else ""
            old_image = row[COL_OLD_IMAGE] if COL_OLD_IMAGE < len(row) else ""
            no = row[COL_NO] if COL_NO < len(row) else ""
            
            if product_name and old_image:  # Only include rows with both name and old_image
                products.append({
                    'row_number': idx,
                    'name': product_name,
                    'old_image_path': old_image,
                    'no': no
                })
    
    return products

def download_image_from_path(image_path, save_path):
    """Download an image from a local path or URL."""
    # If it starts with a date pattern like "2021-12-19_", it's likely a local file reference
    # Look for it in the INPUT_DIR
    if os.path.exists(image_path):
        # It's a file path
        shutil.copy(image_path, save_path)
        print(f"Copied from local path: {image_path}")
        return True
    
    # Check if it's in INPUT_DIR
    local_file = None
    for root, dirs, files in os.walk(INPUT_DIR):
        for file in files:
            if image_path in file or file in image_path:
                local_file = os.path.join(root, file)
                break
        if local_file:
            break
    
    if local_file and os.path.exists(local_file):
        shutil.copy(local_file, save_path)
        print(f"Found and copied from: {local_file}")
        return True
    
    # If it's a URL, download it
    if image_path.startswith('http'):
        response = requests.get(image_path)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                f.write(response.content)
            print(f"Downloaded from URL: {image_path}")
            return True
    
    print(f"Warning: Could not find or download image: {image_path}")
    return False

def upload_to_drive(file_path, filename, folder_id=None):
    """Upload a file to Google Drive and return its shareable link."""
    creds = get_google_credentials()
    service = build('drive', 'v3', credentials=creds)
    
    file_metadata = {'name': filename}
    if folder_id:
        file_metadata['parents'] = [folder_id]
    
    media = MediaFileUpload(file_path, mimetype='image/jpeg')
    
    file = service.files().create(
        body=file_metadata,
        media_body=media,
        fields='id, webViewLink, webContentLink'
    ).execute()
    
    # Make the file publicly accessible
    permission = {
        'type': 'anyone',
        'role': 'reader'
    }
    service.permissions().create(
        fileId=file.get('id'),
        body=permission
    ).execute()
    
    # Return direct link to image
    file_id = file.get('id')
    direct_link = f"https://drive.google.com/uc?export=view&id={file_id}"
    
    print(f"Uploaded to Drive: {filename} -> {direct_link}")
    return direct_link

def append_single_link_to_sheet(row_number, image_link, link_index):
    """Append a single image link to the Google Sheet at the specified index.
    
    Args:
        row_number: The row number in the sheet (1-indexed)
        image_link: The Drive link to append
        link_index: Index 0-8 representing which of the 9 images this is
    """
    creds = get_google_credentials()
    service = build('sheets', 'v4', credentials=creds)
    
    # Convert column index to letter
    def col_to_letter(col_idx):
        result = ""
        while col_idx >= 0:
            result = chr(col_idx % 26 + ord('A')) + result
            col_idx = col_idx // 26 - 1
        return result
    
    # Calculate the specific column for this link
    col_idx = COL_NEW_IMAGES_START + link_index
    col_letter = col_to_letter(col_idx)
    range_name = f"{SHEET_NAME}!{col_letter}{row_number}"
    
    # Prepare the value
    body = {
        'values': [[image_link]]
    }
    
    result = service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range=range_name,
        valueInputOption='RAW',
        body=body
    ).execute()
    
    print(f"✓ Appended link to sheet: Cell {col_letter}{row_number}")

# --- Helper Functions ---

def setup_driver():
    options = Options()
    # options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    return driver

def clean_filename(filename):
    return "".join([c for c in filename if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).rstrip()

def remove_gemini_logo(image_path):
    """Remove Gemini logo using AI-powered content-aware fill.
    
    Uses Stable Diffusion inpainting model for photorealistic results.
    Preserves original image size and uses a tight mask around the logo.
    QUALITY FOCUSED: 25 steps, 768px, guidance 9.0 for best results.
    
    Args:
        image_path: Path to the image file
    
    Returns:
        True if processing succeeded, False otherwise
    """
    try:
        from diffusers import AutoPipelineForInpainting
        import torch
        import numpy as np
        
        # Try GPU first, with CPU fallback if OOM
        use_gpu = True
        
        # Check if CUDA/MPS is available for GPU acceleration
        if torch.cuda.is_available():
            device = "cuda"
            dtype = torch.float16
            print("🤖 Using CUDA GPU for AI logo removal")
        elif torch.backends.mps.is_available():
            device = "mps"
            dtype = torch.float32  # MPS has issues with float16
            print("🤖 Using Apple Silicon GPU for AI logo removal")
        else:
            device = "cpu"
            dtype = torch.float32
            use_gpu = False
            print("🤖 Using CPU for AI logo removal (slower)")
        
        try:
            # Load the inpainting pipeline with optimizations
            pipe = AutoPipelineForInpainting.from_pretrained(
                "runwayml/stable-diffusion-inpainting",
                torch_dtype=dtype,
                safety_checker=None
            )
            
            if use_gpu:
                pipe = pipe.to(device)
                
                # AGGRESSIVE memory optimizations
                pipe.enable_attention_slicing(1)  # Maximum slicing
                pipe.enable_vae_slicing()  # Slice VAE for less memory
                
                # For MPS specifically, enable CPU offloading
                if device == "mps":
                    try:
                        pipe.enable_model_cpu_offload()
                    except:
                        pass
            
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                print("⚠️ GPU out of memory, falling back to CPU...")
                device = "cpu"
                dtype = torch.float32
                use_gpu = False
                
                pipe = AutoPipelineForInpainting.from_pretrained(
                    "runwayml/stable-diffusion-inpainting",
                    torch_dtype=dtype,
                    safety_checker=None
                )
            else:
                raise
        
        # Load image
        img = Image.open(image_path).convert("RGB")
        original_width, original_height = img.size
        
        # For large images, process at lower resolution then upscale
        max_dimension = 768  # QUALITY: 768px for better results
        needs_resize = max(original_width, original_height) > max_dimension
        
        if needs_resize:
            scale = max_dimension / max(original_width, original_height)
            work_width = int(original_width * scale)
            work_height = int(original_height * scale)
            work_width = (work_width // 8) * 8
            work_height = (work_height // 8) * 8
            img_work = img.resize((work_width, work_height), Image.Resampling.LANCZOS)
        else:
            work_width = (original_width // 8) * 8
            work_height = (original_height // 8) * 8
            if work_width != original_width or work_height != original_height:
                img_work = img.resize((work_width, work_height), Image.Resampling.LANCZOS)
            else:
                img_work = img
        
        # Calculate logo area (scaled if image was resized)
        if needs_resize:
            logo_height = int(90 * scale)
            logo_width = int(160 * scale)
        else:
            logo_height = 90
            logo_width = 160
        
        offset_from_bottom = 5
        offset_from_right = 5
        
        # Create mask
        mask = Image.new("L", (work_width, work_height), 0)
        mask_array = np.array(mask)
        
        # Calculate logo region
        mask_top = work_height - logo_height - offset_from_bottom
        mask_bottom = work_height - offset_from_bottom
        mask_left = work_width - logo_width - offset_from_right
        mask_right = work_width - offset_from_right
        
        # Create feathered mask for smoother blending
        core_height = int(logo_height * 0.7)
        core_width = int(logo_width * 0.7)
        
        core_top = work_height - core_height - offset_from_bottom - int((logo_height - core_height) / 2)
        core_bottom = core_top + core_height
        core_left = work_width - core_width - offset_from_right - int((logo_width - core_width) / 2)
        core_right = core_left + core_width
        
        mask_array[core_top:core_bottom, core_left:core_right] = 255
        
        # Add feathered edges
        feather_size = min(15, core_height // 4, core_width // 4)
        for i in range(feather_size):
            alpha = int(255 * (i / feather_size))
            if core_left - i - 1 >= mask_left:
                mask_array[core_top:core_bottom, core_left - i - 1] = alpha
            if core_right + i < mask_right:
                mask_array[core_top:core_bottom, core_right + i] = alpha
            if core_top - i - 1 >= mask_top:
                mask_array[core_top - i - 1, core_left:core_right] = alpha
            if core_bottom + i < mask_bottom:
                mask_array[core_bottom + i, core_left:core_right] = alpha
        
        mask = Image.fromarray(mask_array)
        
        # Progress callback with per-step updates
        num_steps = 25  # QUALITY: 25 steps for better results
        print(f"🎨 AI logo removal ({num_steps} steps)...")
        
        step_times = []
        
        def progress_callback(step, timestep, latents):
            """Show progress for EVERY step with ETA"""
            current_step = step + 1
            percent = int(current_step / num_steps * 100)
            
            # Calculate ETA
            if len(step_times) > 0:
                avg_step_time = sum(step_times) / len(step_times)
                remaining_steps = num_steps - current_step
                eta_seconds = avg_step_time * remaining_steps
                eta_str = f" | ETA: {int(eta_seconds)}s"
            else:
                eta_str = ""
            
            # Progress bar
            bar_length = 20
            filled = int(bar_length * current_step / num_steps)
            bar = "█" * filled + "░" * (bar_length - filled)
            
            print(f"\r   [{bar}] {percent:3d}%{eta_str}", end="", flush=True)
            
            # Track step time
            if hasattr(progress_callback, 'last_time'):
                step_time = time.time() - progress_callback.last_time
                step_times.append(step_time)
            progress_callback.last_time = time.time()
        
        # Initialize timing
        progress_callback.last_time = time.time()
        
        try:
            # Generate inpainting with QUALITY SETTINGS
            result = pipe(
                prompt="seamless background continuation, photorealistic, high quality, natural lighting, coherent textures",
                negative_prompt="text, logo, watermark, signature, artifacts, distortion, blurry",
                image=img_work,
                mask_image=mask,
                num_inference_steps=num_steps,  # 25 steps for quality
                guidance_scale=9.0,  # Strong prompt adherence
                strength=0.99,  # High strength for complete logo removal
                height=work_height,
                width=work_width,
                callback=progress_callback,
                callback_steps=1  # Update on EVERY step
            ).images[0]
            
            print(" ✓")
            
        except RuntimeError as e:
            if "out of memory" in str(e).lower() and use_gpu:
                print("\n⚠️ GPU OOM, retrying on CPU...")
                
                # Clear GPU memory
                del pipe
                if device == "mps":
                    torch.mps.empty_cache()
                elif device == "cuda":
                    torch.cuda.empty_cache()
                
                # Reload on CPU
                pipe = AutoPipelineForInpainting.from_pretrained(
                    "runwayml/stable-diffusion-inpainting",
                    torch_dtype=torch.float32,
                    safety_checker=None
                )
                
                result = pipe(
                    prompt="seamless background continuation, photorealistic, high quality, natural lighting, coherent textures",
                    negative_prompt="text, logo, watermark, signature, artifacts, distortion, blurry",
                    image=img_work,
                    mask_image=mask,
                    num_inference_steps=num_steps,
                    guidance_scale=9.0,
                    strength=0.99,
                    height=work_height,
                    width=work_width,
                    callback=progress_callback,
                    callback_steps=1
                ).images[0]
                
                print(" ✓")
            else:
                raise
        
        # Upscale back to original size if needed
        if needs_resize or result.size != (original_width, original_height):
            result = result.resize((original_width, original_height), Image.Resampling.LANCZOS)
        
        # Save result
        result.save(image_path, quality=95)
        print(f"✅ Logo removed ({core_width}x{core_height})")
        return True
        
    except Exception as e:
        print(f"⚠️ AI logo removal failed: {e}")
        print("📝 Falling back to patch-based method...")
        
        # Fallback to patch-based method
        try:
            import cv2
            import numpy as np
            
            img = cv2.imread(image_path)
            if img is None:
                return False
            
            height, width = img.shape[:2]
            
            logo_height = 120
            logo_width = 200
            offset_from_bottom = 5
            offset_from_right = 5
            
            if width <= (logo_width + offset_from_right) or height <= (logo_height + offset_from_bottom):
                return False
            
            mask_top = height - logo_height - offset_from_bottom
            mask_bottom = height - offset_from_bottom
            mask_left = width - logo_width - offset_from_right
            mask_right = width - offset_from_right
            
            sample_width = logo_width
            sample_left = max(0, mask_left - sample_width - 50)
            sample_right = sample_left + sample_width
            
            sample_patch = img[mask_top:mask_bottom, sample_left:sample_right].copy()
            
            if sample_patch.shape[:2] != (mask_bottom - mask_top, mask_right - mask_left):
                sample_patch = cv2.resize(sample_patch, (mask_right - mask_left, mask_bottom - mask_top))
            
            result = img.copy()
            result[mask_top:mask_bottom, mask_left:mask_right] = sample_patch
            
            blend_size = 15
            for i in range(blend_size):
                alpha = i / blend_size
                result[mask_top:mask_bottom, mask_left + i] = \
                    (alpha * sample_patch[:, i] + (1 - alpha) * img[mask_top:mask_bottom, mask_left + i]).astype(np.uint8)
            
            for i in range(blend_size):
                alpha = i / blend_size
                result[mask_top + i, mask_left:mask_right] = \
                    (alpha * sample_patch[i, :] + (1 - alpha) * img[mask_top + i, mask_left:mask_right]).astype(np.uint8)
            
            cv2.imwrite(image_path, result, [cv2.IMWRITE_JPEG_QUALITY, 95])
            print(f"✓ Removed logo (fallback patch-based method)")
            return True
            
        except Exception as fallback_error:
            print(f"❌ Fallback also failed: {fallback_error}")
            return False

def download_latest_image(driver, save_path):
    """Download the latest generated image from Gemini."""
    time.sleep(15) 
    
    # Find all images in the conversation
    images = driver.find_elements(By.TAG_NAME, "img")
    
    target_img_url = None
    for img in reversed(images):
        src = img.get_attribute("src")
        width = img.get_attribute("naturalWidth")
        if src and "googleusercontent" in src and width and int(width) > 300:
            target_img_url = src
            break
    
    if target_img_url:
        session = requests.Session()
        for cookie in driver.get_cookies():
            session.cookies.set(cookie['name'], cookie['value'])
        
        response = session.get(target_img_url)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                f.write(response.content)
            
            if not os.path.exists(save_path):
                 raise Exception(f"Verification Failed: File {save_path} not found after write.")
            
            if os.path.getsize(save_path) == 0:
                 raise Exception(f"Verification Failed: File {save_path} is empty (0 bytes).")
                 
            print(f"Verified and Saved: {save_path}")
        else:
            raise Exception(f"Failed to download image source. Status: {response.status_code}")
    else:
        raise Exception("Could not find generated image in the DOM.")

def move_mouse_to_element(driver, element):
    actions = ActionChains(driver)
    actions.move_to_element(element).perform()
    time.sleep(0.5)

def click_element(driver, element):
    move_mouse_to_element(driver, element)
    element.click()

def type_text(driver, element, text):
    move_mouse_to_element(driver, element)
    element.click()
    for line in text.split('\n'):
        element.send_keys(line)
        element.send_keys(Keys.SHIFT + Keys.ENTER)

def show_menu_and_get_selection(products):
    """Show interactive menu and get user's processing selection.
    
    Returns:
        tuple: (start_index, end_index, mode_description)
    """
    print("\n" + "="*60)
    print("🚀 GEMINI AUTOMATION TOOL")
    print("="*60)
    print(f"\nTotal products in sheet: {len(products)}")
    print("\nWhat would you like to do?")
    print("\n1. Process ALL products (from beginning)")
    print("2. Start from a specific INDEX")
    print("3. Process a SPECIFIC product by name")
    print("4. Process a RANGE of products")
    print("\nEnter your choice (1-4): ", end='')
    
    choice = input().strip()
    
    # Estimated time per product (in minutes)
    # 9 images × ~2 min per image = ~18 minutes per product
    TIME_PER_PRODUCT = 18
    
    if choice == '1':
        # Process all
        start_idx = 0
        end_idx = len(products)
        total_products = len(products)
        mode = "Processing ALL products"
        
    elif choice == '2':
        # Start from specific index
        print(f"\nEnter starting index (0 to {len(products)-1}): ", end='')
        start_idx = int(input().strip())
        end_idx = len(products)
        total_products = end_idx - start_idx
        mode = f"Processing from index {start_idx} to end"
        
    elif choice == '3':
        # Specific product by name
        print("\nEnter product name (or part of it): ", end='')
        search_name = input().strip().lower()
        
        # Find matching products
        matches = []
        for idx, product in enumerate(products):
            if search_name in product['name'].lower():
                matches.append((idx, product))
        
        if not matches:
            print(f"\n❌ No products found matching '{search_name}'")
            print("Please try again.\n")
            return show_menu_and_get_selection(products)
        
        if len(matches) == 1:
            start_idx = matches[0][0]
            end_idx = start_idx + 1
            total_products = 1
            mode = f"Processing single product: {matches[0][1]['name']}"
        else:
            print(f"\nFound {len(matches)} matching products:")
            for i, (idx, product) in enumerate(matches[:10]):
                print(f"  {i+1}. [{idx}] {product['name']}")
            if len(matches) > 10:
                print(f"  ... and {len(matches) - 10} more")
            
            print(f"\nEnter number to select (1-{min(len(matches), 10)}), or 'all' to process all matches: ", end='')
            selection = input().strip()
            
            if selection.lower() == 'all':
                start_idx = matches[0][0]
                end_idx = matches[-1][0] + 1
                total_products = len(matches)
                mode = f"Processing all {len(matches)} matching products"
            else:
                selected = matches[int(selection) - 1]
                start_idx = selected[0]
                end_idx = start_idx + 1
                total_products = 1
                mode = f"Processing single product: {selected[1]['name']}"
    
    elif choice == '4':
        # Range
        print(f"\nEnter starting index (0 to {len(products)-1}): ", end='')
        start_idx = int(input().strip())
        print(f"Enter ending index ({start_idx + 1} to {len(products)-1}): ", end='')
        end_idx = int(input().strip()) + 1
        total_products = end_idx - start_idx
        mode = f"Processing range: index {start_idx} to {end_idx-1}"
    
    else:
        print("\n❌ Invalid choice. Please try again.\n")
        return show_menu_and_get_selection(products)
    
    # Calculate estimated time
    total_minutes = total_products * TIME_PER_PRODUCT
    hours = total_minutes // 60
    minutes = total_minutes % 60
    
    print("\n" + "="*60)
    print(f"📋 {mode}")
    print(f"📊 Products to process: {total_products}")
    print(f"⏱️  Estimated time: {hours}h {minutes}m" if hours > 0 else f"⏱️  Estimated time: {minutes} minutes")
    print("="*60)
    print("\nProceed? (y/n): ", end='')
    
    confirm = input().strip().lower()
    if confirm != 'y':
        print("\n❌ Cancelled by user.\n")
        return None, None, None
    
    return start_idx, end_idx, mode

def background_image_processor(task_queue, DRIVE_FOLDER_ID):
    """Background worker that processes images in parallel.
    
    Handles logo removal, Drive upload, and sheet append while
    Gemini is generating the next image.
    """
    while True:
        task = task_queue.get()
        
        if task is None:  # Poison pill to stop the thread
            task_queue.task_done()
            break
        
        try:
            save_path, drive_filename, product_row, link_index = task
            
            # Process in background while next image generates
            print(f"\n🔄 Background: Processing {os.path.basename(save_path)}...")
            
            # Remove logo with progress
            remove_gemini_logo(save_path)
            
            # Upload to Drive
            print(f"📤 Uploading to Drive...")
            drive_link = upload_to_drive(save_path, drive_filename, DRIVE_FOLDER_ID)
            
            # Append to sheet
            print(f"📝 Updating sheet...")
            append_single_link_to_sheet(product_row, drive_link, link_index)
            
            # Delete local file
            os.remove(save_path)
            print(f"✅ Background: Completed {os.path.basename(save_path)}\n")
            
        except Exception as e:
            print(f"❌ Background error: {e}")
        
        finally:
            task_queue.task_done()

def main():
    # Check Google API setup
    if not DRIVE_FOLDER_ID:
        print("WARNING: DRIVE_FOLDER_ID is not set in the configuration!")
        print("Images will be uploaded to the root of your Drive.")
        response = input("Continue anyway? (y/n): ")
        if response.lower() != 'y':
            return
    
    # Test Google credentials
    try:
        print("Testing Google API credentials...")
        get_google_credentials()
        print("✓ Google API credentials validated successfully!")
    except Exception as e:
        print(f"ERROR: Failed to authenticate with Google API: {e}")
        print("Please follow the instructions in SETUP_GOOGLE_API.md")
        return
    
    # Create temp download directory
    if not os.path.exists(TEMP_DOWNLOAD_DIR):
        os.makedirs(TEMP_DOWNLOAD_DIR)
    
    # Get all products from sheet
    print("\nReading products from Google Sheet...")
    products = get_all_products_from_sheet()
    
    if not products:
        print("No products found in sheet with valid names and old_image paths!")
        return
    
    # Show menu and get selection
    start_idx, end_idx, mode_description = show_menu_and_get_selection(products)
    
    if start_idx is None:
        # User cancelled
        return
    
    # Filter products based on selection
    selected_products = products[start_idx:end_idx]
    
    print(f"\n✅ {mode_description}")
    print(f"Will process {len(selected_products)} product(s)\n")

    driver = setup_driver()
    wait = WebDriverWait(driver, 10)
    
    # Login Phase
    driver.get(GEMINI_URL)
    print("Please log in to Google Gemini if you haven't already.")
    input("Press Enter here in the terminal once you are logged in and ready to start...")
    
    # Start background worker thread for parallel processing
    print("\n🚀 Starting background processor for parallel execution...")
    task_queue = queue.Queue(maxsize=2)  # Limit queue to prevent too many pending tasks
    worker_thread = threading.Thread(
        target=background_image_processor,
        args=(task_queue, DRIVE_FOLDER_ID),
        daemon=True
    )
    worker_thread.start()
    print("✅ Background processor ready\n")
    
    # Track start time for progress estimation
    import datetime
    start_time = datetime.datetime.now()
    
    for list_index, product in enumerate(selected_products):
        actual_index = start_idx + list_index  # Actual index in full list
        print(f"\n{'='*60}")
        print(f"Processing {list_index + 1}/{len(selected_products)}: {product['name']}")
        print(f"Actual index: {actual_index} | Row: {product['row_number']} | NO: {product['no']}")
        print(f"{'='*60}\n")
        
        retry_count = 0
        max_retries = 50
        
        while retry_count < max_retries:
            try:
                # Refresh for clean state
                if list_index > 0 or retry_count > 0:
                     driver.get(GEMINI_URL)
                     time.sleep(3)

                # Prepare source image reference
                safe_name = clean_filename(product['name'])[:50]
                old_image_path = product['old_image_path']
                
                # Check if OLD_IMAGE is a Google Drive link
                is_drive_link = 'drive.google.com' in old_image_path
                
                # Create temp folder for outputs
                image_output_dir = os.path.join(OUTPUT_BASE_DIR, f"{actual_index}_{safe_name}")
                if not os.path.exists(image_output_dir):
                    os.makedirs(image_output_dir)

                # Provide source image to Gemini
                if is_drive_link:
                    print(f"Using Google Drive link directly: {old_image_path}")
                    # Don't upload - we'll paste the link with each prompt
                    source_reference = old_image_path
                    use_link_mode = True
                else:
                    print(f"Downloading and uploading local file: {old_image_path}")
                    # Download and upload the file
                    source_image_path = os.path.join(TEMP_DOWNLOAD_DIR, f"{safe_name}_source.jpg")
                    
                    if not download_image_from_path(old_image_path, source_image_path):
                        raise Exception(f"Could not download source image: {old_image_path}")
                    
                    # Upload to Gemini
                    print("Locating 'Add' button...")
                    add_button = None
                    possible_xpaths = [
                        "//button[contains(@aria-label, 'upload')]",
                        "//button[contains(@aria-label, 'Add')]",
                        "//mat-icon[text()='add']/ancestor::button"
                    ]
                    
                    for xpath in possible_xpaths:
                        try:
                            add_button = driver.find_element(By.XPATH, xpath)
                            if add_button.is_displayed():
                                break
                        except:
                            continue
                    
                    if add_button:
                        click_element(driver, add_button)
                        time.sleep(1)
                        
                        upload_option = None
                        upload_xpaths = [
                            "//div[text()='Upload files']",
                            "//span[text()='Upload files']",
                            "//div[contains(text(), 'Upload files')]",
                            "//span[contains(text(), 'Upload files')]",
                            "//div[contains(@aria-label, 'Upload files')]"
                        ]
                        
                        for path in upload_xpaths:
                            try:
                                elem = driver.find_element(By.XPATH, path)
                                if elem.is_displayed():
                                    upload_option = elem
                                    break
                            except:
                                continue
                                
                        if upload_option:
                            click_element(driver, upload_option)
                            time.sleep(1)
                    
                    file_input = driver.find_element(By.XPATH, "//input[@type='file']")
                    file_input.send_keys(source_image_path)
                    print("Source image uploaded to Gemini.")
                    
                    try:
                        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                    except:
                        pass
                    time.sleep(5)
                    
                    source_reference = None
                    use_link_mode = False
                
                # Generate variations for each prompt
                for prompt_idx, prompt in enumerate(PROMPTS):
                    print(f"\n--- Prompt {prompt_idx + 1}/{len(PROMPTS)} ---")
                    
                    for variation in range(VARIATIONS_PER_PROMPT):
                        print(f"Generating variation {variation + 1}/{VARIATIONS_PER_PROMPT}...")
                        
                        # For variations 2 and 3, refresh to new chat
                        if variation > 0:
                            driver.get(GEMINI_URL)
                            time.sleep(3)
                        
                        # Find input box
                        input_box = wait.until(
                            EC.presence_of_element_located((By.XPATH, "//div[@role='textbox'] | //div[@contenteditable='true']"))
                        )
                        
                        # If using Drive link mode, add from Drive using the link
                        if use_link_mode:
                            # First, try to close any open lightbox/overlay that might be blocking the UI
                            try:
                                print("Checking for and closing any UI overlays...")
                                # Press Escape to close lightbox
                                ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                                time.sleep(0.5)
                                # Try clicking outside any overlay
                                try:
                                    body = driver.find_element(By.TAG_NAME, "body")
                                    ActionChains(driver).move_to_element_with_offset(body, 10, 10).click().perform()
                                    time.sleep(0.5)
                                except:
                                    pass
                            except:
                                pass
                            
                            print("Adding file from Google Drive...")
                            
                            # Click the + button
                            add_button = None
                            possible_xpaths = [
                                "//button[contains(@aria-label, 'upload')]",
                                "//button[contains(@aria-label, 'Add')]",
                                "//mat-icon[text()='add']/ancestor::button"
                            ]
                            
                            for xpath in possible_xpaths:
                                try:
                                    add_button = driver.find_element(By.XPATH, xpath)
                                    if add_button.is_displayed():
                                        break
                                except:
                                    continue
                            
                            if add_button:
                                click_element(driver, add_button)
                                time.sleep(1)
                                
                                # Click "Add from Drive" option
                                print("Clicking 'Add from Drive'...")
                                drive_option = None
                                drive_xpaths = [
                                    "//div[text()='Add from Drive']",
                                    "//span[text()='Add from Drive']",
                                    "//div[contains(text(), 'Google Drive')]",
                                    "//span[contains(text(), 'Google Drive')]"
                                ]
                                
                                for path in drive_xpaths:
                                    try:
                                        elem = driver.find_element(By.XPATH, path)
                                        if elem.is_displayed():
                                            drive_option = elem
                                            break
                                    except:
                                        continue
                                
                                if drive_option:
                                    click_element(driver, drive_option)
                                    time.sleep(2)
                                    
                                    # Wait for Drive picker iframe to load
                                    print("Waiting for Drive picker...")
                                    time.sleep(2)
                                    
                                    # Switch to the Drive picker iframe
                                    try:
                                        iframes = driver.find_elements(By.TAG_NAME, "iframe")
                                        drive_iframe = None
                                        for iframe in iframes:
                                            src = iframe.get_attribute("src")
                                            if src and "docs.google.com/picker" in src:
                                                drive_iframe = iframe
                                                break
                                        
                                        if drive_iframe:
                                            driver.switch_to.frame(drive_iframe)
                                            print("Switched to Drive picker iframe")
                                            time.sleep(1)
                                            
                                            # Find the search box and paste the Drive link
                                            print("Pasting Drive link in search...")
                                            search_box = None
                                            search_xpaths = [
                                                "//input[@type='text']",
                                                "//input[@aria-label='Search']",
                                                "//input[contains(@placeholder, 'Search')]",
                                                "//input"
                                            ]
                                            
                                            for xpath in search_xpaths:
                                                try:
                                                    search_box = driver.find_element(By.XPATH, xpath)
                                                    if search_box.is_displayed():
                                                        break
                                                except:
                                                    continue
                                            
                                            if search_box:
                                                search_box.click()
                                                time.sleep(0.5)
                                                search_box.clear()
                                                search_box.send_keys(source_reference)
                                                time.sleep(0.5)
                                                # Press Enter to search
                                                search_box.send_keys(Keys.ENTER)
                                                print("Pressed Enter to search")
                                                time.sleep(3)  # Wait for search results to appear
                                                
                                                # Click on the file result to select it
                                                print("Clicking on file result to select...")
                                                try:
                                                    # Try various selectors for the file item
                                                    file_result = None
                                                    file_selectors = [
                                                        "//div[contains(@class, 'picker-photo-album-photo-item')]",
                                                        "//div[contains(@role, 'option')]",
                                                        "//div[contains(@class, 'picker-item')]",
                                                        "//div[contains(@data-id, '')][@role='option']"
                                                    ]
                                                    
                                                    for selector in file_selectors:
                                                        try:
                                                            file_result = driver.find_element(By.XPATH, selector)
                                                            if file_result.is_displayed():
                                                                break
                                                        except:
                                                            continue
                                                    
                                                    if file_result:
                                                        click_element(driver, file_result)
                                                        print("Clicked on file result")
                                                        time.sleep(2)  # Wait for Insert button to appear
                                                    else:
                                                        print("Warning: Could not find file result to click")
                                                except Exception as e:
                                                    print(f"Error clicking file result: {e}")
                                                
                                                # Now click Insert button (should appear bottom-right after selecting file)
                                                print("Looking for Insert button...")
                                                time.sleep(1)  # Extra wait for button to appear
                                                try:
                                                    # Try multiple selectors for Insert button
                                                    insert_button = None
                                                    insert_selectors = [
                                                        "//button[contains(text(), 'Insert')]",
                                                        "//button[contains(text(), 'Select')]",
                                                        "//button[contains(@aria-label, 'Insert')]",
                                                        "//button[@name='ok']",
                                                        "//button[contains(@class, 'picker-insert')]"
                                                    ]
                                                    
                                                    for selector in insert_selectors:
                                                        try:
                                                            insert_button = driver.find_element(By.XPATH, selector)
                                                            if insert_button.is_displayed() and insert_button.is_enabled():
                                                                print(f"Found Insert button with selector: {selector}")
                                                                break
                                                        except:
                                                            continue
                                                    
                                                    if insert_button:
                                                        click_element(driver, insert_button)
                                                        print("✓ Clicked Insert button")
                                                        time.sleep(2)
                                                    else:
                                                        print("WARNING: Could not find Insert button!")
                                                        # Try to find any button and print them for debugging
                                                        all_buttons = driver.find_elements(By.TAG_NAME, "button")
                                                        print(f"Found {len(all_buttons)} buttons in iframe")
                                                        for btn in all_buttons[:5]:  # Print first 5
                                                            try:
                                                                print(f"  Button text: '{btn.text}' | aria-label: '{btn.get_attribute('aria-label')}'")
                                                            except:
                                                                pass
                                                except Exception as e:
                                                    print(f"Error finding/clicking Insert button: {e}")



                                            else:
                                                print("Warning: Could not find search box in Drive picker iframe")
                                            
                                            # Switch back to main content
                                            driver.switch_to.default_content()
                                            print("Switched back to main content")
                                        else:
                                            print("Warning: Could not find Drive picker iframe")
                                    except Exception as e:
                                        print(f"Error interacting with Drive picker: {e}")
                                        driver.switch_to.default_content()  # Make sure we switch back
                                else:
                                    print("Warning: Could not find 'Add from Drive' option")
                            
                            # Get input box again after adding file
                            input_box = wait.until(
                                EC.presence_of_element_located((By.XPATH, "//div[@role='textbox'] | //div[@contenteditable='true']"))
                            )
                        
                        # Type the prompt
                        type_text(driver, input_box, prompt)
                        time.sleep(1)
                        
                        # Send
                        send_button = None
                        try:
                            send_button = driver.find_element(By.XPATH, "//button[contains(@aria-label, 'Send')] | //button//mat-icon[text()='send']")
                        except:
                            pass
                            
                        if send_button:
                            click_element(driver, send_button)
                        else:
                            input_box.send_keys(Keys.ENTER)

                        print(f"Sent Prompt {prompt_idx + 1}, Variation {variation + 1}...")
                        
                        # Wait and download result
                        time.sleep(20) 
                        
                        save_name = f"prompt_{prompt_idx + 1}_var_{variation + 1}.jpg"
                        save_path = os.path.join(image_output_dir, save_name)
                        download_latest_image(driver, save_path)
                        
                        # Queue for background processing (logo removal + upload + sheet)
                        drive_filename = f"{safe_name}_p{prompt_idx + 1}_v{variation + 1}.jpg"
                        link_index = (prompt_idx * VARIATIONS_PER_PROMPT) + variation
                        
                        print(f"📥 Queuing for background processing...")
                        task_queue.put((save_path, drive_filename, product['row_number'], link_index))
                        print(f"✅ Queued! Gemini will generate next image while this processes in background\n")
                    
                    # After completing all variations for this prompt, start a new chat for the next prompt
                    if prompt_idx < len(PROMPTS) - 1:  # Don't refresh after the last prompt
                        print(f"\n✓ Completed all variations for Prompt {prompt_idx + 1}")
                        print("Starting new chat for next prompt...")
                        driver.get(GEMINI_URL)
                        time.sleep(3)
                
                # Clean up
                if os.path.exists(image_output_dir):
                    shutil.rmtree(image_output_dir)
                if os.path.exists(source_image_path):
                    os.remove(source_image_path)
                
                print(f"\n✅ Successfully processed product: {product['name']}")
                
                # Show progress and time estimates
                elapsed = datetime.datetime.now() - start_time
                completed = list_index + 1
                remaining = len(selected_products) - completed
                
                if completed > 0:
                    avg_time_per_product = elapsed.total_seconds() / completed
                    estimated_remaining = datetime.timedelta(seconds=avg_time_per_product * remaining)
                    
                    print(f"\n📊 PROGRESS: {completed}/{len(selected_products)} products completed")
                    print(f"⏱️  Elapsed time: {str(elapsed).split('.')[0]}")
                    if remaining > 0:
                        print(f"⏱️  Estimated remaining: {str(estimated_remaining).split('.')[0]}")
                    print("")
                
                break

            except Exception as e:
                retry_count += 1
                print(f"Error processing product {actual_index} (Attempt {retry_count}/{max_retries}): {e}")
                
                if retry_count >= max_retries:
                    print(f"FAILED: Could not process product at index {actual_index} after {max_retries} attempts.")
                    print(f"Product: {product['name']}")
                    print(f"Returning stop index: {actual_index}")
                    driver.quit()
                    return actual_index
                
                print("Waiting 30 seconds before retrying...")
                time.sleep(30)

    # Wait for all background tasks to complete
    print("\n⏳ Waiting for background processing to complete...")
    task_queue.join()
    
    # Stop the worker thread
    task_queue.put(None)
    worker_thread.join()
    print("✅ All background tasks completed!\n")

    print("\n" + "="*60)
    print("All products processed successfully!")
    print("="*60)
    driver.quit()

if __name__ == "__main__":
    main()
