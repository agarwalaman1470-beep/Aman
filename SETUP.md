# InstantPhotos - Setup & Configuration

## Issues Fixed

✅ **Fixed all errors:**
- ✓ Missing `.env` file - now created with template
- ✓ Environment variables not loaded properly - reordered load_dotenv()
- ✓ Error handling in image processing - improved with specific error checks
- ✓ PIL image mode handling - better RGBA/LA/P conversion logic
- ✓ Cloudinary configuration validation - added checks before upload
- ✓ Dependencies - added version pins to requirements.txt

## Setup Instructions

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API Keys

Edit the `.env` file in the project root and add your API credentials:

```env
# Remove.bg API Key
# Get your free API key from: https://remove.bg/api
REMOVE_BG_API_KEY=your_remove_bg_api_key_here

# Cloudinary Configuration
# Get credentials from: https://cloudinary.com/console
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
```

### Getting API Keys

#### Remove.bg API Key:
1. Go to https://remove.bg/api
2. Sign up for a free account (50 API calls/month free)
3. Copy your API key from the dashboard
4. Paste it in the `.env` file

#### Cloudinary Configuration:
1. Go to https://cloudinary.com/console
2. Sign up for a free account
3. Find your Cloud Name, API Key, and API Secret in the dashboard
4. Add these to your `.env` file

### 3. Run the Application
```bash
python app.py
```

The app will be available at: `http://localhost:5000`

## Features

✅ **Image Processing:**
- Automatic background removal using remove.bg API
- Cloudinary AI enhancement (restoration + quality optimization)
- Support for multiple photos in one batch
- Customizable photo dimensions and spacing
- Automatic A4 sheet layout with multiple pages

✅ **User Interface:**
- Drag & drop file upload
- Manual cropping tool for each photo
- Advanced options (width, height, spacing, border)
- Real-time PDF preview
- Download PDF sheets directly

## Troubleshooting

### "api_key_not_configured" Error
- Ensure your `.env` file has valid API keys
- Check that REMOVE_BG_API_KEY is set correctly

### "quota_exceeded" Error (429)
- You've exceeded the remove.bg API quota for this month
- Upgrade your remove.bg plan or wait for the monthly reset

### "cloudinary_config_missing" Error
- Ensure CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET are all set in `.env`

### Image processing fails with no obvious error
- Check the Flask console output for detailed error messages
- Ensure the image has a clear subject (face detection)
- Try a different image format (JPG, PNG, or WEBP)

## Notes

- Both APIs have free tiers, perfect for testing
- Ensure images contain identifiable subjects for best results
- The app runs in debug mode by default - change `debug=True` to `debug=False` in production
- PDF is generated at 300 DPI for high quality printing
