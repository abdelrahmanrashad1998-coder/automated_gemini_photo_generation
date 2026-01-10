
import os
import time
import shutil
import pickle
import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager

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
    print(f"Found {len(products)} products to process from sheet.\n")
    
    if not products:
        print("No products found in sheet with valid names and old_image paths!")
        return

    driver = setup_driver()
    wait = WebDriverWait(driver, 10)
    
    # Login Phase
    driver.get(GEMINI_URL)
    print("Please log in to Google Gemini if you haven't already.")
    input("Press Enter here in the terminal once you are logged in and ready to start...")
    
    for index, product in enumerate(products):
        if index < 31:  # Skip processing already done
            continue
            
        print(f"\n{'='*60}")
        print(f"Processing {index + 1}/{len(products)}: {product['name']}")
        print(f"Row: {product['row_number']} | NO: {product['no']}")
        print(f"{'='*60}\n")
        
        retry_count = 0
        max_retries = 50
        
        while retry_count < max_retries:
            try:
                # Refresh for clean state
                if index > 0 or retry_count > 0:
                     driver.get(GEMINI_URL)
                     time.sleep(3)

                # Download the source image from old_image_path
                safe_name = clean_filename(product['name'])[:50]
                source_image_path = os.path.join(TEMP_DOWNLOAD_DIR, f"{safe_name}_source.jpg")
                
                if not download_image_from_path(product['old_image_path'], source_image_path):
                    raise Exception(f"Could not download source image: {product['old_image_path']}")
                
                # Create temp folder for outputs
                image_output_dir = os.path.join(OUTPUT_BASE_DIR, f"{index}_{safe_name}")
                if not os.path.exists(image_output_dir):
                    os.makedirs(image_output_dir)

                # Upload source image to Gemini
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
                    
                    print("Clicking 'Upload files'...")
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
                    else:
                        print("Could not find 'Upload files' option...")
                
                # Upload the source image
                file_input = driver.find_element(By.XPATH, "//input[@type='file']")
                file_input.send_keys(source_image_path)
                print("Source image sent to Gemini.")
                
                try:
                    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                except:
                    pass
                time.sleep(5)
                
                # Generate variations for each prompt
                for prompt_idx, prompt in enumerate(PROMPTS):
                    print(f"\n--- Prompt {prompt_idx + 1}/{len(PROMPTS)} ---")
                    
                    for variation in range(VARIATIONS_PER_PROMPT):
                        print(f"Generating variation {variation + 1}/{VARIATIONS_PER_PROMPT}...")
                        
                        # For variations 2 and 3, refresh and re-upload
                        if variation > 0:
                            driver.get(GEMINI_URL)
                            time.sleep(3)
                            
                            # Re-upload source image
                            add_button = None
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
                            
                            try:
                                ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                            except:
                                pass
                            time.sleep(5)
                        
                        # Find input box and type prompt
                        input_box = wait.until(
                            EC.presence_of_element_located((By.XPATH, "//div[@role='textbox'] | //div[@contenteditable='true']"))
                        )
                        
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
                        
                        # Upload to Google Drive
                        drive_filename = f"{safe_name}_p{prompt_idx + 1}_v{variation + 1}.jpg"
                        drive_link = upload_to_drive(save_path, drive_filename, DRIVE_FOLDER_ID)
                        
                        # Calculate link index and append to sheet
                        link_index = (prompt_idx * VARIATIONS_PER_PROMPT) + variation
                        append_single_link_to_sheet(product['row_number'], drive_link, link_index)
                        
                        # Delete local file
                        os.remove(save_path)
                        print(f"Deleted local temporary file: {save_path}")
                
                # Clean up
                if os.path.exists(image_output_dir):
                    shutil.rmtree(image_output_dir)
                if os.path.exists(source_image_path):
                    os.remove(source_image_path)
                
                print(f"\n✓ Successfully processed product: {product['name']}")
                break

            except Exception as e:
                retry_count += 1
                print(f"Error processing product {index} (Attempt {retry_count}/{max_retries}): {e}")
                
                if retry_count >= max_retries:
                    print(f"FAILED: Could not process product at index {index} after {max_retries} attempts.")
                    print(f"Product: {product['name']}")
                    print(f"Returning stop index: {index}")
                    driver.quit()
                    return index
                
                print("Waiting 30 seconds before retrying...")
                time.sleep(30)

    print("\n" + "="*60)
    print("All products processed successfully!")
    print("="*60)
    driver.quit()

if __name__ == "__main__":
    main()
