# Configuration Helper for gemini_auto.py

"""
This file helps you configure the Google API integration.
Fill in the values below and copy them to gemini_auto.py
"""

# ============================================================
# STEP 1: Get your Google Sheet URL
# ============================================================
# Example: https://docs.google.com/spreadsheets/d/1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik/edit
# The SPREADSHEET_ID is already set to: 1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik

SPREADSHEET_ID = "1icmzxHuiMiiB15D4uqY1JwczP-fXK-ABs3unz6Qzwik"

# ============================================================
# STEP 2: Get your Google Drive Folder ID
# ============================================================
# 1. Go to Google Drive
# 2. Create or navigate to the folder where you want to store images
# 3. Open the folder
# 4. Copy the ID from the URL:
#    Example: https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz
#    The folder ID is: 1AbCdEfGhIjKlMnOpQrStUvWxYz

DRIVE_FOLDER_ID = ""  # PASTE YOUR FOLDER ID HERE (between the quotes)

# ============================================================
# STEP 3: Configure Sheet Structure
# ============================================================
# Update these if your sheet has different columns
# Columns are 0-indexed (A=0, B=1, C=2, D=3, etc.)

SHEET_NAME = "Sheet1"  # Change if your sheet has a different tab name

# Column indices (0-indexed):
COL_PRODUCT_NAME = 0     # Column A: Product Name
COL_DESCRIPTION = 1      # Column B: Description  
COL_OLD_IMAGE = 2        # Column C: Old Image Link (NEVER modified)
COL_NEW_IMAGES_START = 3 # Column D: Start of 9 new image links (D through L)

# ============================================================
# SHEET STRUCTURE EXAMPLE
# ============================================================
# Your sheet should look like this:
#
# | A (Product) | B (Desc) | C (Old Image) | D | E | F | G | H | I | J | K | L |
# |-------------|----------|---------------|---|---|---|---|---|---|---|---|---|
# | Product 1   | Desc...  | old_link      |   |   |   |   |   |   |   |   |   |
# | Product 2   | Desc...  | old_link      |   |   |   |   |   |   |   |   |   |
#
# Columns D-L (9 columns total) will be filled with:
# - Prompt 1, Variation 1
# - Prompt 1, Variation 2
# - Prompt 1, Variation 3
# - Prompt 2, Variation 1
# - Prompt 2, Variation 2
# - Prompt 2, Variation 3
# - Prompt 3, Variation 1
# - Prompt 3, Variation 2
# - Prompt 3, Variation 3

# ============================================================
# IMPORTANT NOTES
# ============================================================
# 1. The script matches products by filename to product name in column A
# 2. Column C (old_image) will NEVER be modified
# 3. If a product is re-run, only columns D-L will be updated
# 4. Make sure your Google Sheet has headers in row 1
# 5. Product names should match your image filenames (without extension)

print("Configuration Template")
print("=" * 60)
print(f"Spreadsheet ID: {SPREADSHEET_ID}")
print(f"Drive Folder ID: {DRIVE_FOLDER_ID or '❌ NOT SET - REQUIRED!'}")
print(f"Sheet Name: {SHEET_NAME}")
print(f"Product Name Column: {COL_PRODUCT_NAME} (Column A)")
print(f"Description Column: {COL_DESCRIPTION} (Column B)")
print(f"Old Image Column: {COL_OLD_IMAGE} (Column C)")
print(f"New Images Start Column: {COL_NEW_IMAGES_START} (Column D)")
print("=" * 60)
print()

if not DRIVE_FOLDER_ID:
    print("⚠️  WARNING: DRIVE_FOLDER_ID is not set!")
    print("Please follow these steps:")
    print("1. Go to Google Drive: https://drive.google.com")
    print("2. Create a new folder or open an existing one")
    print("3. Copy the folder ID from the URL")
    print("4. Paste it in DRIVE_FOLDER_ID above")
    print("5. Copy the configuration to gemini_auto.py")
else:
    print("✅ Configuration looks good!")
    print("Copy these values to gemini_auto.py in the Google Configuration section")
