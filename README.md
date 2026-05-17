# PixelLock

A secure web application for image steganography with advanced authentication and two-factor verification.

## Overview

PixelLock is a Flask-based platform that enables users to securely hide data within images using sophisticated steganography techniques. It combines robust security features including strong password enforcement, TOTP-based two-factor authentication, JWT token management, and rate limiting to provide a comprehensive secure experience.

## Features

### 🔐 Security Features
- **Strong Password Requirements**: Enforces passwords with minimum 8 characters, uppercase, lowercase, numbers, and special characters
- **Two-Factor Authentication (2FA)**: TOTP-based authentication with QR code generation
- **JWT Token Authentication**: Stateless authentication using JSON Web Tokens
- **Rate Limiting**: Sliding-window rate limiter to prevent brute-force attacks
- **Password Hashing**: Secure password storage using cryptographic hashing
- **Email Validation**: Gmail-only email support with strict validation

### 📸 Steganography Features
- Hide sensitive data within image files
- Non-destructive data encoding in images
- Retrieve hidden data from encoded images

### 👤 User Management
- User registration with validation
- Secure login with password verification
- Two-factor authentication setup
- User data persistence with atomic file operations

## Requirements

- Python 3.8 or higher
- Flask >= 3.0.0
- cryptography >= 41.0.0
- PyJWT >= 2.7.0
- Pillow >= 10.0.0
- qrcode >= 7.4.2

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/Sudhasri-ui/Pixellock.git
   cd Pixellock
   ```

2. **Create a virtual environment** (recommended)
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment**
   - **Windows:**
     ```bash
     venv\Scripts\activate
     ```
   - **macOS/Linux:**
     ```bash
     source venv/bin/activate
     ```

4. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

### Environment Variables
Create a `.env` file in the project root (optional):
```
FLASK_ENV=development
FLASK_DEBUG=True
```

### Max Upload Size
The default maximum upload size is set to 16 MB. To modify this, edit `app.py`:
```python
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024   # Change this value
```

## Usage

1. **Start the application**
   ```bash
   python app.py
   ```

2. **Access the web interface**
   Open your browser and navigate to:
   ```
   http://localhost:5000
   ```

3. **Register a new account**
   - Navigate to the registration page
   - Create a username and strong password
   - Provide a gmail.com email address
   - Save your TOTP secret or scan the QR code with an authenticator app (Google Authenticator, Authy, etc.)

4. **Login**
   - Enter your credentials
   - Verify with your TOTP code
   - Access your dashboard

5. **Use Steganography**
   - Upload an image
   - Encode data into the image
   - Download the encoded image
   - Share securely without revealing hidden data

## Project Structure

```
PixelLock/
├── app.py                      # Main Flask application
├── security.py                 # Security utilities (hashing, JWT, TOTP, etc.)
├── PIL.py                      # Image processing utilities
├── requirements.txt            # Python dependencies
├── users.json                  # User database (auto-created)
├── static/
│   ├── css/
│   │   └── styles.css         # Application styling
│   └── js/
│       ├── auth.js            # Authentication logic
│       ├── dashboard.js       # Dashboard functionality
│       └── steg.js            # Steganography operations
└── templates/
    ├── index.html             # Login/dashboard page
    └── landing.html           # Landing page
```

## API Endpoints

### Authentication

- **POST** `/api/register` - Register a new user
  - Body: `{ username, password, email }`

- **POST** `/api/login` - Login with credentials
  - Body: `{ username, password }`

- **POST** `/api/verify-2fa` - Verify TOTP code
  - Body: `{ temp_token, totp_code }`

### Steganography

- **POST** `/api/encode` - Encode data into image
- **POST** `/api/decode` - Extract hidden data from image

## Security Considerations

⚠️ **Important Security Notes:**

1. **Change Default Configurations**: Always modify default settings for production use
2. **HTTPS Only**: Use HTTPS in production environments
3. **Secret Key**: Update Flask secret key in production
4. **Database**: Consider using a proper database (PostgreSQL, MySQL) instead of JSON file for production
5. **Rate Limiting**: Adjust rate limits based on your requirements
6. **Email Verification**: Implement actual email verification in production
7. **TOTP Backup**: Ensure users securely store TOTP backup codes
8. **Environment Variables**: Store sensitive data in environment variables, not in code

## Testing

Run the test suite:
```bash
python test_register.py
```

## Development

### Code Standards
- Follow PEP 8 Python style guide
- Use meaningful variable and function names
- Add docstrings to functions
- Include comments for complex logic

### Common Issues

**Issue**: `ModuleNotFoundError: No module named 'PIL'`
- **Solution**: Install Pillow: `pip install pillow`

**Issue**: `"Only @gmail.com addresses are allowed"`
- **Solution**: The current implementation only supports Gmail addresses. Modify the `EMAIL_RE` pattern in `app.py` to support other email providers if needed.

**Issue**: TOTP codes not working
- **Solution**: Ensure your device time is synchronized. TOTP codes are time-sensitive.

## Contributing

Contributions are welcome! Please feel free to fork this repository and submit pull requests for any improvements.

## License

This project is open source and available under the MIT License.

## Author

**Sudhasri-ui**

## Support

For issues, questions, or suggestions, please open an issue on the GitHub repository:
https://github.com/Sudhasri-ui/Pixellock/issues

## Disclaimer

This software is provided as-is. Users are responsible for ensuring compliance with applicable laws and regulations regarding encryption and data protection in their jurisdiction.

---

**Last Updated**: May 2026
