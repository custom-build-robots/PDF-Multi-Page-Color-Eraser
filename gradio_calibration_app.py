"""
PDF Multi-Page Color Eraser - Gradio Web Application

This application provides a web-based interface for removing specific colors from PDF documents
and images. It uses HSV color space filtering to identify and replace target colors with white,
making it ideal for cleaning scanned documents, removing annotations, or erasing specific ink colors.

Features:
- Support for both PDF files and image formats (PNG, JPG, BMP, TIFF, GIF)
- Live color calibration with interactive color picker
- Batch processing for multiple files
- Preserves original file formats in output
- Real-time preview of cleaning results

Developed with CURSOR - AI-powered code editor
https://cursor.sh/

Author: Developed with assistance from CURSOR AI
License: See LICENSE file or repository for details
"""

import cv2
import numpy as np
from pdf2image import convert_from_path, pdfinfo_from_path
import os
from PIL import Image
import gradio as gr
import tempfile
from pathlib import Path

# Global cache variables to avoid re-rendering PDF when only sliders/colors change
# This improves performance by caching the current page image
cached_page_index = -1
cached_bgr = None
current_file_path = None
current_file_type = None  # 'pdf' or 'image'
cached_original_rgb = None  # Cache original RGB image for zoom functionality
current_zoom_level = 1.0  # Track current zoom level for coordinate mapping
zoom_center_x = 0.5  # Zoom center X position (0.0 to 1.0)
zoom_center_y = 0.5  # Zoom center Y position (0.0 to 1.0)

def get_total_pages(pdf_path):
    """
    Safely retrieves page count from a PDF file using pdfinfo_from_path.
    
    Args:
        pdf_path (str): Path to the PDF file
        
    Returns:
        int: Total number of pages in the PDF, defaults to 1 on error
        
    Note: Developed with CURSOR AI assistance
    """
    try:
        info = pdfinfo_from_path(pdf_path)
        return int(info.get("Pages", 1))
    except Exception as e:
        print(f"Metadata Error: {e}")
        return 1

def hex_to_hsv(hex_color):
    """
    Convert a hex color code to HSV color space.
    
    Args:
        hex_color (str): Hex color code (e.g., "#FF0000" or "FF0000")
        
    Returns:
        numpy.ndarray: HSV values as [H, S, V]
        
    Note: Developed with CURSOR AI assistance
    """
    hex_color = hex_color.lstrip('#')
    rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    bgr = np.uint8([[[rgb[2], rgb[1], rgb[0]]]])
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[0][0]
    return hsv

def apply_color_filter(img_bgr, target_hex, tolerance):
    """
    Apply color filtering to remove/replace target color with white.
    
    Uses HSV color space for more intuitive color matching. The tolerance parameter
    controls how closely colors must match the target. Higher tolerance = more colors removed.
    
    Args:
        img_bgr (numpy.ndarray): Input image in BGR format (OpenCV standard)
        target_hex (str): Target color in hex format (e.g., "#0000FF" for blue)
        tolerance (int): Color matching tolerance (2-80, higher = more aggressive)
        
    Returns:
        numpy.ndarray: Filtered image in RGB format with target colors replaced by white
        
    Note: 
        - Handles HSV hue wrap-around for red colors (spans 0 and 179)
        - Uses morphological operations to clean up the mask
        - Developed with CURSOR AI assistance
    """
    if img_bgr is None: return None
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    target_hsv = hex_to_hsv(target_hex)
    
    h_tol = int(tolerance)
    s_tol = int(tolerance * 3)
    v_tol = int(tolerance * 3)
    
    # Force dtype to np.uint8 to prevent OpenCV Assertion errors
    lower = np.array([
        max(0, int(target_hsv[0]) - h_tol), 
        max(20, int(target_hsv[1]) - s_tol), 
        max(20, int(target_hsv[2]) - v_tol)
    ], dtype=np.uint8)
    
    upper = np.array([
        min(179, int(target_hsv[0]) + h_tol), 
        255, 
        255
    ], dtype=np.uint8)
    
    mask = cv2.inRange(hsv, lower, upper)
    
    # Handle Red/Hue wrap-around (Red spans across 0 and 179 in HSV)
    if int(target_hsv[0]) - h_tol < 0:
        l2 = np.array([180 + (int(target_hsv[0]) - h_tol), lower[1], lower[2]], dtype=np.uint8)
        u2 = np.array([179, 255, 255], dtype=np.uint8)
        mask2 = cv2.inRange(hsv, l2, u2)
        mask = cv2.bitwise_or(mask, mask2)
    elif int(target_hsv[0]) + h_tol > 179:
        l2 = np.array([0, lower[1], lower[2]], dtype=np.uint8)
        u2 = np.array([(int(target_hsv[0]) + h_tol) - 180, 255, 255], dtype=np.uint8)
        mask2 = cv2.inRange(hsv, l2, u2)
        mask = cv2.bitwise_or(mask, mask2)

    # Morphological operations to clean up the mask and fill small gaps
    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.dilate(mask, kernel, iterations=1)
    
    # Replace matched colors with white
    result = img_bgr.copy()
    result[mask > 0] = [255, 255, 255]
    return cv2.cvtColor(result, cv2.COLOR_BGR2RGB)

def is_pdf_file(file_path):
    """
    Check if a file is a PDF based on its extension.
    
    Args:
        file_path (str): Path to the file
        
    Returns:
        bool: True if file has .pdf extension, False otherwise
        
    Note: Developed with CURSOR AI assistance
    """
    return Path(file_path).suffix.lower() == '.pdf'

def on_file_upload(uploaded_file):
    """
    Handle file upload event. Resets cache and detects page count on new upload.
    Handles both PDFs and images.
    
    Args:
        uploaded_file: Gradio file object with uploaded file
        
    Returns:
        tuple: (page_slider_update, original_image, cleaned_image, zoom_reset, pan_x_reset, pan_y_reset)
        
    Note: Developed with CURSOR AI assistance
    """
    global cached_page_index, cached_bgr, current_file_path, current_file_type, cached_original_rgb
    if not uploaded_file:
        return gr.update(maximum=1, value=1, visible=True), None, None, gr.update(value=1.0), gr.update(value=0.0), gr.update(value=0.0)
    
    # Handle different Gradio file object formats
    file_path = uploaded_file.name if hasattr(uploaded_file, 'name') else str(uploaded_file)
    
    current_file_path = file_path
    cached_page_index = -1
    cached_original_rgb = None
    
    try:
        if is_pdf_file(file_path):
            current_file_type = 'pdf'
            count = get_total_pages(file_path)
            print(f"PDF detected with {count} pages")
            # Load the first page immediately to show preview
            orig, clean = sync_ui(uploaded_file, 1, "#0000FF", 20, 1.0, 0.0, 0.0)
            if orig is None:
                print("Warning: sync_ui returned None for original image")
            return gr.update(maximum=count, value=1, visible=True), orig, clean, gr.update(value=1.0), gr.update(value=0.0), gr.update(value=0.0)
        else:
            # It's an image file
            current_file_type = 'image'
            print(f"Image file detected: {file_path}")
            # Load the image immediately to show preview
            orig, clean = sync_ui(uploaded_file, 1, "#0000FF", 20, 1.0, 0.0, 0.0)
            if orig is None:
                print("Warning: sync_ui returned None for original image")
            return gr.update(maximum=1, value=1, visible=False), orig, clean, gr.update(value=1.0), gr.update(value=0.0), gr.update(value=0.0)
    except Exception as e:
        import traceback
        print(f"Upload Error: {e}")
        traceback.print_exc()
        return gr.update(maximum=1, value=1, visible=True), None, None, gr.update(value=1.0), gr.update(value=0.0), gr.update(value=0.0)

def apply_zoom(img_rgb, zoom_level, center_x=0.5, center_y=0.5, pan_x=0.0, pan_y=0.0):
    """
    Apply zoom to an image by cropping and resizing around a center point with panning support.
    
    Args:
        img_rgb (numpy.ndarray): Input image in RGB format
        zoom_level (float): Zoom level (1.0 = no zoom, 2.0 = 2x zoom, etc.)
        center_x (float): X coordinate of zoom center (0.0 to 1.0), default 0.5
        center_y (float): Y coordinate of zoom center (0.0 to 1.0), default 0.5
        pan_x (float): Pan offset in X direction (-1.0 to 1.0), default 0.0
        pan_y (float): Pan offset in Y direction (-1.0 to 1.0), default 0.0
        
    Returns:
        numpy.ndarray: Zoomed and panned image
        
    Note: Developed with CURSOR AI assistance
    """
    if img_rgb is None or zoom_level <= 1.0:
        return img_rgb
    
    h, w = img_rgb.shape[:2]
    
    # Calculate crop size based on zoom level
    crop_w = int(w / zoom_level)
    crop_h = int(h / zoom_level)
    
    # Apply pan offset to center position
    # pan_x/y range from -1.0 to 1.0, where 1.0 means full image width/height
    effective_center_x = center_x + pan_x * (1.0 / zoom_level)
    effective_center_y = center_y + pan_y * (1.0 / zoom_level)
    
    # Clamp effective center to valid range
    effective_center_x = max(0.0, min(1.0, effective_center_x))
    effective_center_y = max(0.0, min(1.0, effective_center_y))
    
    # Calculate crop coordinates
    x1 = max(0, int(w * effective_center_x - crop_w / 2))
    y1 = max(0, int(h * effective_center_y - crop_h / 2))
    x2 = min(w, x1 + crop_w)
    y2 = min(h, y1 + crop_h)
    
    # Adjust if crop goes out of bounds
    if x2 - x1 < crop_w:
        x1 = max(0, x2 - crop_w)
    if y2 - y1 < crop_h:
        y1 = max(0, y2 - crop_h)
    
    # Crop and resize back to original size
    cropped = img_rgb[y1:y2, x1:x2]
    zoomed = cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)
    
    return zoomed

def map_zoom_coordinates(click_x, click_y, img_h, img_w, zoom_level, center_x=0.5, center_y=0.5):
    """
    Map click coordinates from zoomed image back to original image coordinates.
    
    Args:
        click_x (int): X coordinate in zoomed image
        click_y (int): Y coordinate in zoomed image
        img_h (int): Original image height
        img_w (int): Original image width
        zoom_level (float): Current zoom level
        center_x (float): Zoom center X position (0.0 to 1.0)
        center_y (float): Zoom center Y position (0.0 to 1.0)
        
    Returns:
        tuple: (original_x, original_y) coordinates in the original image
        
    Note: Developed with CURSOR AI assistance
    """
    if zoom_level <= 1.0:
        return click_x, click_y
    
    # Calculate crop region based on zoom center
    crop_w = int(img_w / zoom_level)
    crop_h = int(img_h / zoom_level)
    
    # Calculate crop offsets based on center position
    x_offset = max(0, int(img_w * center_x - crop_w / 2))
    y_offset = max(0, int(img_h * center_y - crop_h / 2))
    
    # Adjust if crop goes out of bounds
    if x_offset + crop_w > img_w:
        x_offset = img_w - crop_w
    if y_offset + crop_h > img_h:
        y_offset = img_h - crop_h
    
    # Map coordinates from zoomed (resized) image back to crop region
    # The zoomed image shows a cropped portion resized to original dimensions
    # So we need to scale the click coordinates back to the crop region
    original_x = int(click_x / zoom_level) + x_offset
    original_y = int(click_y / zoom_level) + y_offset
    
    # Clamp to image bounds
    original_x = max(0, min(img_w - 1, original_x))
    original_y = max(0, min(img_h - 1, original_y))
    
    return original_x, original_y

def sync_ui(uploaded_file, page_num, target_color, tolerance, zoom_level=1.0, pan_x=0.0, pan_y=0.0):
    """
    Synchronize UI with current settings. Updates preview images when parameters change.
    Uses caching to avoid re-rendering PDF pages unnecessarily.
    
    Args:
        uploaded_file: Gradio file object
        page_num (int): Page number to display (for PDFs)
        target_color (str): Hex color code to remove
        tolerance (int): Color matching tolerance
        zoom_level (float): Zoom level for the original image (1.0 = no zoom)
        pan_x (float): Pan offset in X direction (-1.0 to 1.0)
        pan_y (float): Pan offset in Y direction (-1.0 to 1.0)
        
    Returns:
        tuple: (original_image_rgb, cleaned_image_rgb)
        
    Note: Developed with CURSOR AI assistance
    """
    global cached_page_index, cached_bgr, current_file_type, cached_original_rgb, current_zoom_level, zoom_center_x, zoom_center_y
    if not uploaded_file: return None, None
    
    page_num = int(page_num)
    zoom_level = float(zoom_level)
    pan_x = float(pan_x)
    pan_y = float(pan_y)
    current_zoom_level = zoom_level
    
    # Handle different Gradio file object formats
    file_path = uploaded_file.name if hasattr(uploaded_file, 'name') else str(uploaded_file)
    
    # Only render from file if the user moved to a different page (for PDFs) or if cache is empty
    if cached_page_index != page_num or cached_bgr is None:
        try:
            if is_pdf_file(file_path):
                # Handle PDF file - convert specific page to image
                print(f"Loading PDF page {page_num} from {file_path}")
                pages = convert_from_path(file_path, first_page=page_num, last_page=page_num, dpi=120)
                if pages:
                    img_rgb = np.array(pages[0])
                    cached_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
                    cached_original_rgb = img_rgb.copy()
                    cached_page_index = page_num
                    # Reset zoom center to center of image when loading new page
                    zoom_center_x = 0.5
                    zoom_center_y = 0.5
                    print(f"Successfully loaded PDF page {page_num}")
                else:
                    print(f"Warning: No pages returned from PDF conversion")
                    return None, None
            else:
                # Handle image file - load directly
                print(f"Loading image from {file_path}")
                img = Image.open(file_path)
                img_rgb = np.array(img.convert('RGB'))
                cached_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
                cached_original_rgb = img_rgb.copy()
                cached_page_index = page_num
                # Reset zoom center to center of image when loading new file
                zoom_center_x = 0.5
                zoom_center_y = 0.5
                print(f"Successfully loaded image")
        except Exception as e:
            import traceback
            print(f"Sync Error: {e}")
            traceback.print_exc()
            return None, None

    if cached_bgr is None: return None, None
    
    # Get original RGB image (apply zoom if needed)
    if cached_original_rgb is not None:
        original_rgb = cached_original_rgb.copy()
    else:
        original_rgb = cv2.cvtColor(cached_bgr, cv2.COLOR_BGR2RGB)
    
    # Apply zoom to original image using current zoom center and pan
    if zoom_level > 1.0:
        original_rgb = apply_zoom(original_rgb, zoom_level, center_x=zoom_center_x, center_y=zoom_center_y, pan_x=pan_x, pan_y=pan_y)
    
    # Apply color filter to cached image (no zoom on cleaned version for consistency)
    cleaned_rgb = apply_color_filter(cached_bgr, target_color, tolerance)
    
    return original_rgb, cleaned_rgb

def on_select_color(evt: gr.SelectData, img):
    """
    Handle color selection from image click event.
    Accounts for zoom level to get correct color from original image.
    Also updates zoom center to the clicked position for intuitive zooming.
    
    Args:
        evt: Gradio SelectData event containing click coordinates
        img: Image array from which color is selected (may be zoomed)
        
    Returns:
        tuple: (hex_color_code, zoom_center_x_update, zoom_center_y_update)
        
    Note: Developed with CURSOR AI assistance
    """
    global cached_original_rgb, current_zoom_level, zoom_center_x, zoom_center_y
    
    click_x = evt.index[0]
    click_y = evt.index[1]
    
    # Get color from original image
    if current_zoom_level > 1.0 and cached_original_rgb is not None:
        # If zoomed, map coordinates back to original image
        h, w = cached_original_rgb.shape[:2]
        orig_x, orig_y = map_zoom_coordinates(click_x, click_y, h, w, current_zoom_level, zoom_center_x, zoom_center_y)
        rgb = cached_original_rgb[orig_y, orig_x]
        
        # Update zoom center to clicked position (normalized coordinates)
        zoom_center_x = orig_x / w
        zoom_center_y = orig_y / h
    else:
        # No zoom, use coordinates directly
        rgb = img[click_y, click_x]
        h, w = img.shape[:2]
        # Update zoom center to clicked position (normalized coordinates)
        zoom_center_x = click_x / w
        zoom_center_y = click_y / h
    
    hex_color = '#{:02x}{:02x}{:02x}'.format(rgb[0], rgb[1], rgb[2])
    
    # Return color and trigger UI update with new zoom center
    return hex_color

def save_cleaned_result(uploaded_file, target_color, tolerance):
    """
    Save the cleaned result with the same file type as input.
    Processes the entire file and saves it to a temporary location for download.
    
    Args:
        uploaded_file: Gradio file object
        target_color (str): Hex color code to remove
        tolerance (int): Color matching tolerance
        
    Returns:
        str: Path to the saved cleaned file, or None on error
        
    Note: Developed with CURSOR AI assistance
    """
    if not uploaded_file: return None
    
    try:
        original_path = Path(uploaded_file.name)
        out_path = os.path.join(tempfile.gettempdir(), f"{original_path.stem}_clean{original_path.suffix}")
        
        if is_pdf_file(uploaded_file.name):
            # Process PDF
            pages = convert_from_path(uploaded_file.name, dpi=300)
            cleaned_images = []
            for p in pages:
                bgr = cv2.cvtColor(np.array(p), cv2.COLOR_RGB2BGR)
                filtered_rgb = apply_color_filter(bgr, target_color, tolerance)
                cleaned_images.append(Image.fromarray(filtered_rgb))
            cleaned_images[0].save(out_path, "PDF", save_all=True, append_images=cleaned_images[1:])
        else:
            # Process image - preserve original format
            img = Image.open(uploaded_file.name)
            img_rgb = np.array(img.convert('RGB'))
            bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
            filtered_rgb = apply_color_filter(bgr, target_color, tolerance)
            cleaned_img = Image.fromarray(filtered_rgb)
            
            # Save with original format
            file_ext = original_path.suffix.lower()
            if file_ext in ['.jpg', '.jpeg']:
                cleaned_img.save(out_path, "JPEG", quality=95)
            elif file_ext == '.png':
                cleaned_img.save(out_path, "PNG")
            elif file_ext == '.bmp':
                cleaned_img.save(out_path, "BMP")
            elif file_ext in ['.tiff', '.tif']:
                cleaned_img.save(out_path, "TIFF")
            elif file_ext == '.gif':
                cleaned_img.save(out_path, "GIF")
            else:
                # Default to PNG
                cleaned_img.save(out_path, "PNG")
        
        return out_path
    except Exception as e:
        print(f"Save Error: {e}")
        return None

def batch_process(files, target_color, tolerance):
    """
    Process multiple files in batch, preserving their original file types.
    
    Args:
        files: List of Gradio file objects
        target_color (str): Hex color code to remove
        tolerance (int): Color matching tolerance
        
    Returns:
        list: List of paths to cleaned files
        
    Note: Developed with CURSOR AI assistance
    """
    if not files: return []
    cleaned_paths = []
    for f in files:
        try:
            original_path = Path(f.name)
            out_path = os.path.join(tempfile.gettempdir(), f"{original_path.stem}_clean{original_path.suffix}")
            
            if is_pdf_file(f.name):
                # Process PDF
                pages = convert_from_path(f.name, dpi=300)
                cleaned_images = []
                for p in pages:
                    bgr = cv2.cvtColor(np.array(p), cv2.COLOR_RGB2BGR)
                    filtered_rgb = apply_color_filter(bgr, target_color, tolerance)
                    cleaned_images.append(Image.fromarray(filtered_rgb))
                cleaned_images[0].save(out_path, "PDF", save_all=True, append_images=cleaned_images[1:])
            else:
                # Process image - preserve original format
                img = Image.open(f.name)
                img_rgb = np.array(img.convert('RGB'))
                bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
                filtered_rgb = apply_color_filter(bgr, target_color, tolerance)
                cleaned_img = Image.fromarray(filtered_rgb)
                
                # Save with original format
                file_ext = original_path.suffix.lower()
                if file_ext in ['.jpg', '.jpeg']:
                    cleaned_img.save(out_path, "JPEG", quality=95)
                elif file_ext == '.png':
                    cleaned_img.save(out_path, "PNG")
                elif file_ext == '.bmp':
                    cleaned_img.save(out_path, "BMP")
                elif file_ext in ['.tiff', '.tif']:
                    cleaned_img.save(out_path, "TIFF")
                elif file_ext == '.gif':
                    cleaned_img.save(out_path, "GIF")
                else:
                    # Default to PNG
                    cleaned_img.save(out_path, "PNG")
            
            cleaned_paths.append(out_path)
        except Exception as e:
            print(f"Batch processing error for {f.name}: {e}")
            continue
    
    return cleaned_paths

# title belongs here, theme belongs in launch() for Gradio 6.0 compatibility
with gr.Blocks(title="PDF Multi-Page Eraser") as demo:
    gr.Markdown("# 🎨 PDF Multi-Page Color Eraser (v2.3)")
    gr.Markdown("Made with love by Ingmar Stapel together with CURSOR AI.")
    
    with gr.Tabs():
        with gr.Tab("1. Live Calibration"):
            with gr.Row():
                with gr.Column(scale=1):
                    calib_file = gr.File(label="Upload PDF or Image", file_types=[".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".gif"])
                    page_sel = gr.Slider(minimum=1, maximum=1, step=1, value=1, label="Navigate Page")
                    color_picker = gr.ColorPicker(value="#0000FF", label="Target Ink Color")
                    tolerance = gr.Slider(minimum=2, maximum=80, value=20, label="Color Range (Tolerance)")
                    gr.Markdown("---")
                    gr.Markdown("### Instructions")
                    gr.Markdown("1. **Upload** your PDF or image file. Page count is auto-detected for PDFs.")
                    gr.Markdown("2. **Slide** to navigate through document pages (PDFs only).")
                    gr.Markdown("3. **Set the zoom position** by clicking on the position of your document.")
                    gr.Markdown("4. **Zoom in** or **Zoom out** using the zoom slider.")
                    gr.Markdown("5. **Click** the ink on the left image to select the color.")
                    gr.Markdown("6. **Refine** with the tolerance slider.")

                with gr.Column(scale=2):
                    with gr.Row():
                        with gr.Column():
                            view_orig = gr.Image(
                                label="Original (Click to Pick)", 
                                interactive=True,
                                height=600,
                                elem_id="zoomable_image"
                            )
                            with gr.Row():
                                zoom_slider = gr.Slider(
                                    minimum=1.0, 
                                    maximum=5.0, 
                                    value=1.0, 
                                    step=0.1, 
                                    label="🔍 Zoom Level",
                                    info="Click on image to set zoom center, then use slider to zoom. Drag to pan when zoomed.",
                                    scale=3
                                )
                                zoom_in_btn = gr.Button("🔍+", scale=1, size="sm")
                                zoom_out_btn = gr.Button("🔍-", scale=1, size="sm")
                                zoom_reset_btn = gr.Button("Reset", scale=1, size="sm")
                            pan_x_slider = gr.Slider(
                                minimum=-1.0,
                                maximum=1.0,
                                value=0.0,
                                step=0.05,
                                label="Pan X (left/right)",
                                visible=False
                            )
                            pan_y_slider = gr.Slider(
                                minimum=-1.0,
                                maximum=1.0,
                                value=0.0,
                                step=0.05,
                                label="Pan Y (up/down)",
                                visible=False
                            )
                        view_clean = gr.Image(label="Live Cleaned Result", height=600)
                    download_btn = gr.Button("Clean & Download Cleaned Result", variant="primary")
                    download_file = gr.File(label="Download")

            calib_file.upload(on_file_upload, [calib_file], [page_sel, view_orig, view_clean, zoom_slider, pan_x_slider, pan_y_slider])
            
            input_list = [calib_file, page_sel, color_picker, tolerance, zoom_slider, pan_x_slider, pan_y_slider]
            output_list = [view_orig, view_clean]
            
            page_sel.change(sync_ui, input_list, output_list)
            color_picker.change(sync_ui, input_list, output_list)
            tolerance.change(sync_ui, input_list, output_list)
            zoom_slider.change(sync_ui, input_list, output_list)
            
            # Zoom button handlers
            def zoom_in(zoom_level):
                new_zoom = min(5.0, zoom_level + 0.2)
                return new_zoom
            
            def zoom_out(zoom_level):
                new_zoom = max(1.0, zoom_level - 0.2)
                return new_zoom
            
            def zoom_reset():
                return 1.0
            
            zoom_in_btn.click(
                zoom_in,
                [zoom_slider],
                zoom_slider
            ).then(
                sync_ui,
                input_list,
                output_list
            )
            
            zoom_out_btn.click(
                zoom_out,
                [zoom_slider],
                zoom_slider
            ).then(
                sync_ui,
                input_list,
                output_list
            )
            
            def reset_zoom_and_pan():
                """Reset zoom and pan to defaults."""
                return 1.0, 0.0, 0.0
            
            zoom_reset_btn.click(
                reset_zoom_and_pan,
                None,
                [zoom_slider, pan_x_slider, pan_y_slider]
            ).then(
                sync_ui,
                input_list,
                output_list
            )
            
            # Handle color selection - updates zoom center and refreshes image
            def color_select_with_refresh(evt: gr.SelectData, img):
                """Handle color selection and refresh image with new zoom center."""
                hex_color = on_select_color(evt, img)
                # Reset pan when clicking new position
                # Refresh image with new zoom center
                orig, clean = sync_ui(calib_file.value, page_sel.value, color_picker.value, tolerance.value, zoom_slider.value, 0.0, 0.0)
                return hex_color, orig, clean, gr.update(value=0.0), gr.update(value=0.0)
            
            view_orig.select(
                color_select_with_refresh,
                [view_orig],
                [color_picker, view_orig, view_clean, pan_x_slider, pan_y_slider]
            )
            
            # Add custom JavaScript for mouse wheel zoom and drag-to-pan
            def setup_wheel_zoom():
                """Dummy function to trigger JavaScript on load."""
                return None
            
            demo.load(
                fn=setup_wheel_zoom,
                inputs=None,
                outputs=None,
                js="""
                () => {
                    function setupZoomAndPan() {
                        // Find the zoom slider
                        const labels = Array.from(document.querySelectorAll('label'));
                        let zoomSlider = null;
                        let panXSlider = null;
                        let panYSlider = null;
                        
                        for (const label of labels) {
                            if (label.textContent.includes('Zoom Level')) {
                                const sliderContainer = label.closest('.wrap');
                                if (sliderContainer) {
                                    zoomSlider = sliderContainer.querySelector('input[type="range"]');
                                }
                            }
                            if (label.textContent.includes('Pan X')) {
                                const sliderContainer = label.closest('.wrap');
                                if (sliderContainer) {
                                    panXSlider = sliderContainer.querySelector('input[type="range"]');
                                }
                            }
                            if (label.textContent.includes('Pan Y')) {
                                const sliderContainer = label.closest('.wrap');
                                if (sliderContainer) {
                                    panYSlider = sliderContainer.querySelector('input[type="range"]');
                                }
                            }
                        }
                        
                        // Find the image element
                        const imageContainer = document.querySelector('#zoomable_image');
                        const imageElement = imageContainer ? 
                            (imageContainer.querySelector('img') || imageContainer.querySelector('canvas')) : null;
                        
                        if (imageElement && zoomSlider) {
                            imageElement.style.cursor = 'crosshair';
                            
                            // Mouse wheel zoom
                            imageElement.addEventListener('wheel', (e) => {
                                e.preventDefault();
                                e.stopPropagation();
                                
                                const delta = e.deltaY > 0 ? -0.1 : 0.1;
                                const currentValue = parseFloat(zoomSlider.value) || 1.0;
                                const newValue = Math.max(1.0, Math.min(5.0, currentValue + delta));
                                
                                zoomSlider.value = newValue;
                                
                                // Trigger change event
                                const event = new Event('input', { bubbles: true });
                                zoomSlider.dispatchEvent(event);
                                const changeEvent = new Event('change', { bubbles: true });
                                zoomSlider.dispatchEvent(changeEvent);
                            }, { passive: false });
                            
                            // Drag to pan (only when zoomed)
                            let isDragging = false;
                            let startX = 0;
                            let startY = 0;
                            let startPanX = 0;
                            let startPanY = 0;
                            
                            imageElement.addEventListener('mousedown', (e) => {
                                const zoomLevel = parseFloat(zoomSlider.value) || 1.0;
                                if (zoomLevel > 1.0 && panXSlider && panYSlider) {
                                    isDragging = true;
                                    startX = e.clientX;
                                    startY = e.clientY;
                                    startPanX = parseFloat(panXSlider.value) || 0.0;
                                    startPanY = parseFloat(panYSlider.value) || 0.0;
                                    imageElement.style.cursor = 'move';
                                }
                            });
                            
                            document.addEventListener('mousemove', (e) => {
                                if (isDragging && panXSlider && panYSlider) {
                                    const zoomLevel = parseFloat(zoomSlider.value) || 1.0;
                                    const deltaX = (e.clientX - startX) / (imageElement.width * zoomLevel);
                                    const deltaY = (e.clientY - startY) / (imageElement.height * zoomLevel);
                                    
                                    const newPanX = Math.max(-1.0, Math.min(1.0, startPanX - deltaX));
                                    const newPanY = Math.max(-1.0, Math.min(1.0, startPanY - deltaY));
                                    
                                    panXSlider.value = newPanX;
                                    panYSlider.value = newPanY;
                                    
                                    // Trigger change events
                                    panXSlider.dispatchEvent(new Event('input', { bubbles: true }));
                                    panXSlider.dispatchEvent(new Event('change', { bubbles: true }));
                                    panYSlider.dispatchEvent(new Event('input', { bubbles: true }));
                                    panYSlider.dispatchEvent(new Event('change', { bubbles: true }));
                                }
                            });
                            
                            document.addEventListener('mouseup', () => {
                                if (isDragging) {
                                    isDragging = false;
                                    imageElement.style.cursor = 'crosshair';
                                }
                            });
                        }
                    }
                    
                    // Try multiple times to ensure elements are loaded
                    setTimeout(setupZoomAndPan, 500);
                    setTimeout(setupZoomAndPan, 1500);
                    setTimeout(setupZoomAndPan, 3000);
                }
                """
            )
            
            download_btn.click(
                save_cleaned_result,
                [calib_file, color_picker, tolerance],
                download_file
            )

        with gr.Tab("2. Run Batch"):
            batch_files = gr.File(label="Target PDF or Image Files", file_count="multiple", file_types=[".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".gif"])
            batch_btn = gr.Button("Apply Cleanup to All Files", variant="primary")
            batch_out = gr.File(label="Download Results")
            batch_btn.click(batch_process, [batch_files, color_picker, tolerance], batch_out)

if __name__ == "__main__":
    """
    Main entry point for the Gradio web application.
    
    Launches the web interface on all network interfaces (0.0.0.0) on port 5234.
    This allows access from other devices on the network.
    
    Note: 
        - theme must be here for Gradio 6.0+ compatibility
        - window_title is not a valid param for launch() in Gradio 6.0+
        - Developed with CURSOR AI assistance
    """
    demo.launch(
        server_name="0.0.0.0",  # Listen on all interfaces
        server_port=5234,        # Default port
        theme=gr.themes.Soft()   # Soft theme for better UI
    )
