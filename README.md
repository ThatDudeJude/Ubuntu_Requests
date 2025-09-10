# Ubuntu Image Fetcher

"I am because we are" — Ubuntu Philosophy

## Overview
This project is inspired by the Ubuntu philosophy of community, sharing, and respect. The Ubuntu Image Fetcher is a Python script that allows you to mindfully collect images from the web, organize them, and handle errors gracefully, connecting you to the global community of the internet.

## Features
- Prompts the user for an image URL
- Creates a `Fetched_Images` directory if it doesn't exist
- Downloads the image from the provided URL
- Saves the image with an appropriate filename
- Handles errors gracefully (network issues, invalid URLs, etc.)
- Uses the `requests` library for HTTP requests
- Extracts the filename from the URL or generates one if not available
- Saves images in binary mode

## Getting Started

### Prerequisites
- Python 3.x
- `requests` library (install with `pip install requests`)
- `pillow` library for image processing (install with `pip install pillow`)
- `imagehash` library for duplicate detection (install with `pip install imagehash`)

#### Install all prerequisites:
```bash
pip install requests pillow imagehash
```

### Usage
1. Run the script:
   ```bash
   python assignment.py
   ```
2. Enter the image URL when prompted.

#### Example Output
```
Welcome to the Ubuntu Image Fetcher
A tool for mindfully collecting images from the web

Please enter the image URL: https://example.com/ubuntu-wallpaper.jpg
✓ Successfully fetched: ubuntu-wallpaper.jpg
✓ Image saved to Fetched_Images/ubuntu-wallpaper.jpg

Connection strengthened. Community enriched.
```

## Ubuntu Principles in the Project
- **Community:** Connects to the wider web community to fetch shared resources.
- **Respect:** Handles errors gracefully without crashing.
- **Sharing:** Organizes fetched images for later sharing.
- **Practicality:** Provides a useful tool for collecting and organizing images.

## Assignmet Objectives
- Handle multiple URLs at once
- Implement precautions for downloading from unknown sources
- Prevent downloading duplicate images
- Check important HTTP headers before saving content


## License
This project is for educational purposes.

---

> "A person is a person through other persons." — Ubuntu philosophy
