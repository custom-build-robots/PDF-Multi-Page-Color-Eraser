# PDF Multi-Page Color Eraser

A web-based application for removing specific colors from PDF documents and images. This tool uses HSV color space filtering to identify and replace target colors with white, making it ideal for cleaning scanned documents, removing annotations, or erasing specific ink colors.

**Developed with [CURSOR](https://cursor.sh/) - AI-powered code editor**

![PDF Multi-Page Color Eraser Web Interface](img/PDF_Multi_Page_Color_Eraser.jpg)

## Features

- 🎨 **Interactive Color Picker**: Click on any color in your document to select it for removal
- 📄 **PDF Support**: Process multi-page PDF documents with page-by-page navigation
- 🖼️ **Image Support**: Works with PNG, JPG, JPEG, BMP, TIFF, and GIF formats
- 🔄 **Batch Processing**: Process multiple files at once
- 💾 **Format Preservation**: Output files maintain the same format as input files
- ⚡ **Real-time Preview**: See results instantly as you adjust settings
- 🌐 **Web Interface**: Easy-to-use Gradio web interface accessible from any browser

## Requirements

### System Dependencies

- **Python**: 3.8 or higher
- **poppler-utils**: Required for PDF processing
  ```bash
  sudo apt-get install poppler-utils
  ```

### Python Libraries

All Python dependencies are listed in `requirements.txt`:

- `gradio>=4.0.0` - Web framework for the user interface
- `opencv-python>=4.8.0` - Image processing and computer vision
- `numpy>=1.24.0` - Numerical operations
- `Pillow>=10.0.0` - Image manipulation
- `pdf2image>=1.16.0` - PDF to image conversion

## Installation

### Quick Install (Recommended)

Run the automated installation script:

```bash
chmod +x pdf_clear_install.sh
./pdf_clear_install.sh
```

This script will:
1. Check and install system dependencies
2. Create a Python virtual environment
3. Install all required Python packages
4. Verify the installation

### Manual Installation

1. **Install system dependencies:**
   ```bash
   sudo apt-get update
   sudo apt-get install -y python3 python3-venv poppler-utils
   ```

2. **Create virtual environment:**
   ```bash
   python3 -m venv venv_pdf_cleaner
   source venv_pdf_cleaner/bin/activate
   ```

3. **Install Python packages:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

## Usage

### Starting the Application

1. **Activate the virtual environment:**
   ```bash
   source venv_pdf_cleaner/bin/activate
   ```

2. **Run the application:**
   ```bash
   python gradio_calibration_app.py
   ```

3. **Access the web interface:**
   - Local: http://localhost:5234
   - Network: http://<your-server-ip>:5234

### Using the Application

#### Live Calibration Tab

1. **Upload** your PDF or image file
2. **Navigate** through pages (for PDFs) using the slider
3. **Click** on the color you want to remove in the original image
4. **Adjust** the tolerance slider to fine-tune color matching
5. **Download** the cleaned result

#### Batch Processing Tab

1. **Upload** multiple PDF or image files
2. **Set** your color and tolerance settings (from Live Calibration tab)
3. **Click** "Apply Cleanup to All Files"
4. **Download** all cleaned files

### Color Selection Tips

- **Lower tolerance (2-10)**: Removes only very similar colors
- **Medium tolerance (20-40)**: Good for removing specific ink colors
- **Higher tolerance (50-80)**: Removes broader color ranges (use with caution)

## Systemd Service Setup

To run the application as a background service that starts automatically on system boot:

### Step 1: Create Systemd Service File

Create a service file:

```bash
sudo nano /etc/systemd/system/pdf-cleaner.service
```

### Step 2: Add Service Configuration

Add the following content (adjust paths as needed):

```ini
[Unit]
Description=PDF Multi-Page Color Eraser Web Service
After=network.target

[Service]
Type=simple
User=your-username
Group=your-username
WorkingDirectory=/home/your-username/pdf_cleaner
Environment="PATH=/home/your-username/pdf_cleaner/venv_pdf_cleaner/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
Environment="HOME=/home/your-username"
Environment="TMPDIR=/tmp"
ExecStart=/home/your-username/pdf_cleaner/venv_pdf_cleaner/bin/python gradio_calibration_app.py
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

**Important:** Replace the following placeholders:
- `your-username`: Your Linux username (e.g., `ingmar`)
- `/home/your-username/pdf_cleaner`: Path to your project directory (e.g., `/home/ingmar/software/pdf-cleaner`)

**Note:** Make sure the `User` and `Group` match your actual username. The service must run as your user account (not root) to have proper access to temp directories and file permissions.

### Step 3: Enable and Start the Service

```bash
# Reload systemd to recognize the new service
sudo systemctl daemon-reload

# Enable the service to start on boot
sudo systemctl enable pdf-cleaner.service

# Start the service
sudo systemctl start pdf-cleaner.service

# Check service status
sudo systemctl status pdf-cleaner.service
```

### Step 4: Service Management Commands

```bash
# Stop the service
sudo systemctl stop pdf-cleaner.service

# Start the service
sudo systemctl start pdf-cleaner.service

# Restart the service
sudo systemctl restart pdf-cleaner.service

# View logs
sudo journalctl -u pdf-cleaner.service -f

# Disable auto-start on boot
sudo systemctl disable pdf-cleaner.service
```

### Step 5: Verify Service is Running

Check if the service is active:

```bash
sudo systemctl is-active pdf-cleaner.service
```

The output should be `active`. You can then access the web interface at http://localhost:5234 or http://<your-server-ip>:5234

## Configuration

### Changing the Port

Edit `gradio_calibration_app.py` and modify the `server_port` parameter:

```python
demo.launch(
    server_name="0.0.0.0", 
    server_port=5234,  # Change this to your desired port
    theme=gr.themes.Soft()
)
```

### Network Access

The application listens on `0.0.0.0` by default, allowing access from any device on your network. For security, you may want to:

1. Use a firewall to restrict access
2. Change `server_name` to `127.0.0.1` for local-only access
3. Set up a reverse proxy (nginx/Apache) with authentication

## Troubleshooting

### Installation Issues

- **CD-ROM Repository Error**: If you see errors about `file:/cdrom` repository during installation, this is harmless and can be ignored. The script will continue. To fix permanently, you can comment out the CD-ROM source in `/etc/apt/sources.list` or remove it:
  ```bash
  sudo sed -i '/cdrom/d' /etc/apt/sources.list
  sudo apt-get update
  ```

### PDF Processing Issues

- **Error: "pdftoppm not found"**: Install poppler-utils: `sudo apt-get install poppler-utils`
- **Error: "Permission denied"**: Check file permissions and ensure the user running the service has read access

### Port Already in Use

- Change the port in `gradio_calibration_app.py` or stop the process using port 5234:
  ```bash
  sudo lsof -i :5234
  sudo kill <PID>
  ```

### Module Import Errors

- Ensure virtual environment is activated: `source venv_pdf_cleaner/bin/activate`
- Reinstall dependencies: `pip install -r requirements.txt --force-reinstall`

### Service Won't Start

- Check logs: `sudo journalctl -u pdf-cleaner.service -n 50`
- Verify paths in service file are correct
- Ensure Python executable path is correct in service file

### PDF Processing Errors in Systemd Service

- **Error: "PDFInfoNotInstalledError: Unable to get page count. Is poppler installed and in PATH?"**: 
  The systemd service PATH doesn't include system directories. Update the service file to include the full system PATH:
  
  ```ini
  Environment="PATH=/home/your-username/pdf_cleaner/venv_pdf_cleaner/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
  ```
  
  Then reload and restart the service:
  ```bash
  sudo systemctl daemon-reload
  sudo systemctl restart pdf-cleaner.service
  ```

- **PDF uploads but doesn't display in systemd service**: 
  This is usually a permissions or environment issue. Make sure:
  
  1. The service runs as your user (not root):
     ```ini
     User=your-username
     Group=your-username
     ```
  
  2. Environment variables are set correctly:
     ```ini
     Environment="HOME=/home/your-username"
     Environment="TMPDIR=/tmp"
     ```
  
  3. Check service logs for errors:
     ```bash
     sudo journalctl -u pdf-cleaner.service -n 100 --no-pager
     ```
  
  4. Verify the service user matches your manual execution user:
     ```bash
     whoami  # Check your username
     sudo systemctl show pdf-cleaner.service | grep User
     ```

## Project Structure

```
pdf_cleaner/
├── gradio_calibration_app.py  # Main application file
├── requirements.txt           # Python dependencies
├── pdf_clear_install.sh       # Installation script
├── README.md                  # This file
└── venv_pdf_cleaner/         # Virtual environment (created during installation)
```

## License

See LICENSE file or repository for license details.

## Acknowledgments

- Developed with [CURSOR](https://cursor.sh/) AI assistance
- Built with [Gradio](https://gradio.app/) for the web interface
- Uses [OpenCV](https://opencv.org/) for image processing
- PDF processing powered by [pdf2image](https://github.com/Belval/pdf2image)

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Support

For issues, questions, or feature requests, please open an issue on the repository.

