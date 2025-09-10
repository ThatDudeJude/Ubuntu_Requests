import requests
import os
import hashlib
from urllib.parse import urlparse
import imghdr
import imagehash  # Additional package
from PIL import Image  # Pillow package for image handling
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.retry import Retry
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import logging

# Set up logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)
# Global variables to track downloaded images (for duplicate prevention)
downloaded_hashes = set()
downloaded_perceptual_hashes = set()

def create_session(max_retries=3, backoff_factor=0.5):
    """Create a requests session with retry strategy"""
    session = requests.Session()
    
    # Define retry strategy
    retry_strategy = Retry(
        total=max_retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "HEAD"]
    )
    
    # Create adapter with retry strategy
    adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=100, pool_maxsize=100)
    
    # Mount adapter for both HTTP and HTTPS
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    # Set a custom user-agent
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    
    return session

def is_valid_url(url):
    """Check if the URL uses HTTP/HTTPS and is valid"""
    try:
        result = urlparse(url)
        return all([result.scheme in ['http', 'https'], result.netloc])
    except:
        return False

def check_content_type(response):
    """Check the response headers to see if it is an image"""
    content_type = response.headers.get('content-type')
    return 'image' in content_type

def calculate_file_hash(filepath, chunk_size=8192):
    """Calculate MD5 hash of a file without loading it entirely"""
    hasher = hashlib.md5()
    with open(filepath, 'rb') as f:
        while chunk := f.read(chunk_size):
            hasher.update(chunk)
    return hasher.hexdigest()

def calculate_perceptual_hash(filepath):
    """Calculate perceptual hash of an image to find similar content images"""
    try:
        with Image.open(filepath) as img:
            return str(imagehash.average_hash(img))
    except Exception as e:
        # If unable to calculate perceptual hash
        return None

def is_duplicate_image(filepath, similarity_threshold=5):
    """Check if an image is a duplicate of already downloaded images"""
    global downloaded_hashes, downloaded_perceptual_hashes

    # Calculate content hash
    content_hash = calculate_file_hash(filepath)
    if content_hash in downloaded_hashes:
        return True # Exact duplicate (content hash match)

    # Calculate perceptual hash for similar image detection
    perceptual_hash = calculate_perceptual_hash(filepath)
    if perceptual_hash:
        # Compare with all existing perceptual hashes
        for existing_hash in downloaded_perceptual_hashes:
            # Calculate hamming distance between hashes
            hamming_distance = abs(int(perceptual_hash, 16) - int(existing_hash, 16))
            if hamming_distance < similarity_threshold:
                return True # Similar image based on hamming distance

    return False

def download_image(session, url, save_dir="downloads", timeout=30, max_size=10*1024*1024,
                  max_retries=3, similarity_threshold=5, backoff_factor=0.5):
    """Safely download an image from a URL with retry logic and duplicate checking"""
    global downloaded_hashes, downloaded_perceptual_hashes
    
    if not is_valid_url(url):
        return (url, "Error: Invalid URL")
    
    # Create save directory if it doesn't exist
    os.makedirs(save_dir, exist_ok=True)
    
    # Extract filename from URL or generate one
    filename = os.path.basename(urlparse(url).path)
    if not filename or '.' not in filename:
        filename = f"image_{hash(url)}.jpg"
    
    filepath = os.path.join(save_dir, filename)
    
    # Track retries
    for attempt in range(max_retries + 1):
        try:
            # Get the image with streaming and timeout
            response = session.get(
                url, 
                timeout=timeout, 
                stream=True,
                allow_redirects=True
            )
            response.raise_for_status()
            
            # Check content type
            content_type = response.headers.get('content-type', '')
            if 'image' not in content_type:
                return (url, f"Error: Not an image (Content-Type: {content_type})")                        
            
            
            # Download with size limit
            downloaded_size = 0
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:  # filter out keep-alive chunks
                        downloaded_size += len(chunk)
                        if downloaded_size > max_size:
                            f.close()
                            os.remove(filepath)
                            return (url, "Error: File exceeded size limit during download")
                        f.write(chunk)
            
            # Verify it's actually an image
            if imghdr.what(filepath) is None:
                os.remove(filepath)
                return (url, "Error: Downloaded file is not a valid image")
            
            # Check for duplicates
            is_duplicate= is_duplicate_image(filepath, similarity_threshold)
            if is_duplicate:
                os.remove(filepath)
                return (url, "Skipped: Duplicate image")
            
            # Add to our tracking sets
            content_hash = calculate_file_hash(filepath)
            downloaded_hashes.add(content_hash)
            
            perceptual_hash = calculate_perceptual_hash(filepath)
            if perceptual_hash:
                downloaded_perceptual_hashes.add(perceptual_hash)
            
            return (url, "Success: Successfully downloaded")
            
        except requests.exceptions.Timeout:
            if attempt == max_retries:
                return (url, "Error: Timeout after multiple attempts")
        
        except requests.exceptions.ConnectionError as e:
            # Connection errors and retries
            if attempt == max_retries:
                return (url, "Error: Connection error after multiple attempts")
            
            # Exponential backoff
            time.sleep(backoff_factor * (2 ** attempt))
        
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code
            # Handle specific HTTP errors
            
            if status_code in [404, 403, 401]:
                # Don't retry on these client errors
                return (url, f"Error: HTTP {status_code} - {str(e)}")
            elif attempt == max_retries:
                return (url, f"Error: HTTP {status_code} after multiple attempts: {str(e)}")
            
            # Exponential backoff for server errors
            time.sleep(backoff_factor * (2 ** attempt))
        
        except requests.exceptions.RequestException as e:
            # General request exceptions
            if attempt == max_retries:
                return (url, "Error: Request exception after multiple attempts")
            
            # Exponential backoff
            time.sleep(backoff_factor * (2 ** attempt))
        
        except Exception as e:
            # Clean up if file was partially downloaded
            if os.path.exists(filepath):
                os.remove(filepath)
            return (url, "Error: Unexpected exception")
    
    return (url, "Error: Max retries exceeded")

def download_multiple_images(urls, max_workers=5, save_dir="downloads", timeout=30, 
                            max_size=10*1024*1024, max_retries=3, backoff_factor=0.5, 
                            similarity_threshold=5, timeout_per_url=120):
    """Download multiple images concurrently with safety checks and timeout"""
    global downloaded_hashes, downloaded_perceptual_hashes
    
    # Reset the global sets for a fresh start
    downloaded_hashes = set()
    downloaded_perceptual_hashes = set()
    
    # Create a session
    session = create_session(max_retries, backoff_factor)
    results = {}
    
    try:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all download tasks
            future_to_url = {
                executor.submit(
                    download_image, 
                    url, 
                    session, 
                    save_dir, 
                    timeout, 
                    max_size, 
                    max_retries, 
                    backoff_factor, 
                    similarity_threshold
                ): url for url in urls
            }
            
            # Process results as they complete
            for future in as_completed(future_to_url, timeout=timeout_per_url * len(urls)):
                url = future_to_url[future]
                try:
                    result = future.result(timeout=timeout_per_url)
                    results[url] = result[1]
                    logger.info(f"{url}: {result[1]}")
                except TimeoutError:
                    results[url] = "Error: Processing timed out"
                    logger.error(f"{url}: Processing timed out")
                except Exception as e:
                    results[url] = f"Unexpected error during processing: {str(e)}"
                    logger.error(f"{url}: {str(e)}")
    
    finally:
        # Close the session
        session.close()
    
    return results


def main():
    print("Welcome to the Ubuntu Image Fetcher")
    print("A tool for mindfully collecting images from the web\n")
    
    # Ask user for number of URLs
    try:
        num_urls = int(input("How many image URLs will you provide? "))
        img_urls = []
        for i in range(num_urls):
            url = input(f"Enter URL #{i+1}: ").strip()
            img_urls.append(url)
    except Exception as e:
        print("Invalid input. Exiting.")
        return
    
    try:
        # Download images
        results = download_multiple_images(
            img_urls, 
            max_workers=5, 
            save_dir="Fetched_Images", 
            timeout=30, 
            max_size=10*1024*1024, 
            max_retries=3, 
            backoff_factor=0.5, 
            similarity_threshold=5, 
            timeout_per_url=120
        )
        
        # Summary of results
        success_count = sum(1 for result in results.values() if "Success" in result)
        error_count = len(results) - success_count
        
        print(f"\nDownload complete. {success_count} images downloaded successfully, {error_count} errors encountered.")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()


