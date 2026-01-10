
import os
import time
import shutil
import pickle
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
GEMINI_URL = "https://gemini.google.com/app"

# Google Configuration
SPREADSHEET_ID = "1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik"
DRIVE_FOLDER_ID = "13H45x7myAyW5Jc0sqXbWO8cH6vlenRj4"  # SET THIS: Get from your Drive folder URL
SCOPES = [
    'https://www.googleapis.com/auth/drive.file',
    'https://www.googleapis.com/auth/spreadsheets'
]

# Sheet column configuration (0-indexed)
# Adjust these based on your actual sheet structure
SHEET_NAME = "Sheet1"  # Change if your sheet has a different name
COL_PRODUCT_NAME = 0  # Column A (0-indexed)
COL_DESCRIPTION = 1   # Column B
COL_OLD_IMAGE = 2     # Column C
COL_NEW_IMAGES_START = 3  # Column D - where the 9 new image links start

VARIATIONS_PER_PROMPT = 3  # Generate 3 variations for each prompt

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

def find_product_row_in_sheet(product_name):
    """Find the row number for a given product name in the sheet."""
    creds = get_google_credentials()
    service = build('sheets', 'v4', credentials=creds)
    
    # Read all product names from column A
    range_name = f"{SHEET_NAME}!A:A"
    result = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=range_name
    ).execute()
    
    values = result.get('values', [])
    
    for idx, row in enumerate(values):
        if row and row[0].strip() == product_name.strip():
            return idx + 1  # Sheets are 1-indexed
    
    return None

def update_sheet_with_links(product_name, image_links):
    """Update the Google Sheet with image links for a product."""
    creds = get_google_credentials()
    service = build('sheets', 'v4', credentials=creds)
    
    row_number = find_product_row_in_sheet(product_name)
    
    if row_number is None:
        print(f"Warning: Product '{product_name}' not found in sheet. Skipping sheet update.")
        return
    
    # Convert column index to letter
    def col_to_letter(col_idx):
        result = ""
        while col_idx >= 0:
            result = chr(col_idx % 26 + ord('A')) + result
            col_idx = col_idx // 26 - 1
        return result
    
    # Update cells starting from COL_NEW_IMAGES_START
    start_col = col_to_letter(COL_NEW_IMAGES_START)
    end_col = col_to_letter(COL_NEW_IMAGES_START + len(image_links) - 1)
    range_name = f"{SHEET_NAME}!{start_col}{row_number}:{end_col}{row_number}"
    
    # Prepare the values as a single row
    values = [image_links]
    
    body = {
        'values': values
    }
    
    result = service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range=range_name,
        valueInputOption='RAW',
        body=body
    ).execute()
    
    print(f"Updated {result.get('updatedCells')} cells in sheet for product: {product_name}")

# --- Helper Functions ---

def setup_driver():
    options = Options()
    # options.add_argument("--headless") # Commented out to allow manual login and visual check
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    return driver

def recursive_find_images(directory):
    valid_extensions = ('.jpg', '.jpeg', '.png', '.webp')
    image_paths = []
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.lower().endswith(valid_extensions):
                image_paths.append(os.path.join(root, file))
    return sorted(image_paths)

def clean_filename(filename):
    return "".join([c for c in filename if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).rstrip()

def download_latest_image(driver, save_path):
    """Download the latest generated image from Gemini."""
    # NOTE: We do NOT catch exceptions here. We let them bubble up to the main retry loop.
    # This ensures that if download fails, we retry the whole process.
    
    # Wait for generation. The "Generating..." animation or text usually goes away.
    time.sleep(15) 
    
    # Find all images in the conversation
    images = driver.find_elements(By.TAG_NAME, "img")
    
    # Filter for likely generated images
    target_img_url = None
    for img in reversed(images):
        src = img.get_attribute("src")
        width = img.get_attribute("naturalWidth")
        if src and "googleusercontent" in src and width and int(width) > 300:
            target_img_url = src
            break
    
    if target_img_url:
        import requests
        session = requests.Session()
        # Copy cookies from selenium driver
        for cookie in driver.get_cookies():
            session.cookies.set(cookie['name'], cookie['value'])
        
        response = session.get(target_img_url)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                f.write(response.content)
            
            # STRICT VERIFICATION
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
    time.sleep(0.5) # Human-like pause

def click_element(driver, element):
    move_mouse_to_element(driver, element)
    element.click()

def type_text(driver, element, text):
    move_mouse_to_element(driver, element)
    element.click()
    for line in text.split('\n'):
        element.send_keys(line)
        element.send_keys(Keys.SHIFT + Keys.ENTER) # New line without sending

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
    
    images = recursive_find_images(INPUT_DIR)
    if not images:
        print(f"No images found in {INPUT_DIR}")
        return

    print(f"Found {len(images)} images to process.")

    driver = setup_driver()
    wait = WebDriverWait(driver, 10)
    
    # 1. Login Phase (done once)
    driver.get(GEMINI_URL)
    print("Please log in to Google Gemini if you haven't already.")
    input("Press Enter here in the terminal once you are logged in and ready to start...")
    
    for index, image_path in enumerate(images):
        if index < 31:
            continue
        print(f"\n{'='*60}")
        print(f"Processing {index + 1}/{len(images)}: {os.path.basename(image_path)}")
        print(f"{'='*60}\n")
        
        retry_count = 0
        max_retries = 50
        
        while retry_count < max_retries:
            try:
                # Refresh page for each new image to ensure clean state (New Chat)
                if index > 0 or retry_count > 0:
                     driver.get(GEMINI_URL)
                     time.sleep(3) # Wait for page load

                # Create a folder for this image's results
                original_name = os.path.splitext(os.path.basename(image_path))[0]
                safe_name = clean_filename(original_name)[:50] 
                image_output_dir = os.path.join(OUTPUT_BASE_DIR, f"{index}_{safe_name}")
                
                if not os.path.exists(image_output_dir):
                    os.makedirs(image_output_dir)

                # Track all generated image links
                all_image_links = []

                # --- Upload Image Phase ---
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
                    time.sleep(1) # Wait for menu to open
                    
                    # 2. Click "Upload files" to spawn the input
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
                
                # Find the file input
                file_input = driver.find_element(By.XPATH, "//input[@type='file']")
                file_input.send_keys(image_path)
                print("Image path sent to input.")
                
                # Attempt to close dialog if it opened
                try:
                    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                    print("Sent ESCAPE to close file dialog.")
                except:
                    pass
                print("Image uploading...")
                time.sleep(5) # Wait for upload to process
                
                # --- Prompting Phase with Variations ---
                for prompt_idx, prompt in enumerate(PROMPTS):
                    print(f"\n--- Prompt {prompt_idx + 1}/{len(PROMPTS)} ---")
                    
                    for variation in range(VARIATIONS_PER_PROMPT):
                        print(f"Generating variation {variation + 1}/{VARIATIONS_PER_PROMPT}...")
                        
                        # For variations 2 and 3, we need to refresh and re-upload
                        if variation > 0:
                            driver.get(GEMINI_URL)
                            time.sleep(3)
                            
                            # Re-upload image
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
                            file_input.send_keys(image_path)
                            
                            try:
                                ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                            except:
                                pass
                            time.sleep(5)
                        
                        # Find input box
                        input_box = wait.until(
                            EC.presence_of_element_located((By.XPATH, "//div[@role='textbox'] | //div[@contenteditable='true']"))
                        )
                        
                        # Type prompt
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
                        
                        # Wait for generation to finish
                        time.sleep(20) 
                        
                        # Save result locally (temporarily)
                        save_name = f"prompt_{prompt_idx + 1}_var_{variation + 1}.jpg"
                        save_path = os.path.join(image_output_dir, save_name)
                        download_latest_image(driver, save_path)
                        
                        # Upload to Google Drive
                        drive_filename = f"{safe_name}_p{prompt_idx + 1}_v{variation + 1}.jpg"
                        drive_link = upload_to_drive(save_path, drive_filename, DRIVE_FOLDER_ID)
                        all_image_links.append(drive_link)
                        
                        # Delete local file to save space
                        os.remove(save_path)
                        print(f"Deleted local temporary file: {save_path}")
                
                # Update Google Sheet with all links
                print(f"\nUpdating Google Sheet with {len(all_image_links)} image links...")
                update_sheet_with_links(safe_name, all_image_links)
                
                # Clean up the temporary folder
                if os.path.exists(image_output_dir):
                    shutil.rmtree(image_output_dir)
                    print(f"Cleaned up temporary folder: {image_output_dir}")
                
                # If we get here without exception, success!
                print(f"\n✓ Successfully processed image {index + 1}")
                break

            except Exception as e:
                retry_count += 1
                print(f"Error processing image {index} (Attempt {retry_count}/{max_retries}): {e}")
                
                if retry_count >= max_retries:
                    print(f"FAILED: Could not process image at index {index} after {max_retries} attempts.")
                    print(f"Returning stop index: {index}")
                    driver.quit()
                    return index
                
                print("Waiting 30 seconds before retrying...")
                time.sleep(30)

    print("\n" + "="*60)
    print("All images processed successfully!")
    print("="*60)
    driver.quit()

if __name__ == "__main__":
    main()
