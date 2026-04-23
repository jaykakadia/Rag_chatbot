import os
from flask import Flask, send_from_directory
from flask_cors import CORS
from config import config

# Absolute path to the Frontend folder
# __file__ = backend/app/__init__.py  →  dirname x3 = Rag_Chatbot/  →  + 'Frontend'
FRONTEND_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    'Frontend'
)


def create_app(config_name=None):
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'default')

    # Serve Frontend static files (style.css, script.js, etc.) at the root path
    app = Flask(
        __name__,
        static_folder=FRONTEND_DIR,
        static_url_path=''
    )
    app.config.from_object(config[config_name])

    # Allow cross-origin requests (useful during development)
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Ensure upload folder exists on startup
    os.makedirs(app.config.get('UPLOAD_FOLDER', 'uploads'), exist_ok=True)

    # Serve index.html when the user opens http://localhost:5000/
    @app.route('/')
    def index():
        return send_from_directory(FRONTEND_DIR, 'index.html')

    # Register API blueprints
    from app.blueprints.chat import chat_bp
    from app.blueprints.document import document_bp

    app.register_blueprint(chat_bp)
    app.register_blueprint(document_bp)

    return app
