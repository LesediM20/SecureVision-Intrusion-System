# Smart Intrusion Detection System

This is a starter application integrating the existing YuNet/SFace face-recognition workflow with a FastAPI dashboard.

## Important: add your existing model and owner files

The ZIP does not include your locally stored model/biometric files. Copy these from your existing project into this project:

- `intrusion_models/yunet.onnx`
- `intrusion_models/sface.onnx`
- `intrusion_data/owner_face.npy`

Do not share `owner_face.npy`; it contains biometric information.

## Setup on Windows

1. Install Python 3.10 or later.
2. Open PowerShell in this project folder.
3. Create and activate a virtual environment:

   `py -m venv .venv`

   `.\.venv\Scripts\Activate.ps1`

4. Install packages:

   `python -m pip install -r requirements.txt`

5. Copy `.env.example` to `.env` and set a strong `DASHBOARD_PASSWORD` and a long random `SESSION_SECRET`.
6. Confirm that the three model/owner files listed above are in the correct folders.
7. Run:

   `python run.py`

8. Browse to `http://127.0.0.1:8000`.

## Current scope and limitations

- The recognition engine currently checks the largest detected face in a frame and compares it with the registered owner embedding.
- Adding a name in the users database does not enrol that person's face. Multi-person face enrolment/gallery management is not implemented.
- SMS, email and S3 uploads require valid provider credentials in `.env`.
- Local evidence is retained if cloud upload is not configured or fails.
- Camera monitoring runs on the computer hosting this application. The host computer must remain powered on with the webcam connected.
- The included dashboard password login is a basic prototype. Do not expose the development server to the public internet. Before remote deployment, add CSRF protection, robust account management, HTTPS, rate limiting, secure secrets management, and review the privacy/legal requirements for biometric processing.
- A physical siren requires compatible hardware and a separate hardware controller; the included alarm uses the Windows PC speaker.

## Troubleshooting

- If OpenCV cannot open the camera, close other apps using the webcam and check Windows camera permissions.
- If `cv2.FaceDetectorYN` or `cv2.FaceRecognizerSF` is missing, ensure `opencv-contrib-python` is installed in the active environment and remove conflicting OpenCV packages.
- If the owner is incorrectly classified, test lighting and camera quality and validate the original owner registration and threshold before changing the threshold.
