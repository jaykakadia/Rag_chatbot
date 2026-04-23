import os
import uuid
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename

from app.services.vector_service import VectorService

document_bp = Blueprint('document', __name__)
vector_service = VectorService()

ALLOWED_EXTENSIONS = {'pdf', 'txt', 'doc', 'docx', 'csv', 'json'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@document_bp.route('/api/upload', methods=['POST'])
def upload_sources():
    """
    Accepts a list of files to upload as sources for a specific session.
    """
    session_id = request.form.get('sessionId', '')
    raw_files = request.files.getlist('files')
    uploaded_files = [f for f in raw_files if f and f.filename]
    if not uploaded_files:
        return jsonify({'error': 'No valid files provided'}), 400

    saved_sources = []
    upload_folder = current_app.config.get(
        'UPLOAD_FOLDER',
        os.path.join(os.path.dirname(__file__), '..', '..', 'uploads')
    )
    os.makedirs(upload_folder, exist_ok=True)

    for file in uploaded_files:
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_name = f"{uuid.uuid4().hex[:8]}_{filename}"
            file_path = os.path.join(upload_folder, unique_name)
            file.save(file_path)
            
            # Trigger ingestion for the RAG pipeline
            # Note: For production, this should be done in a background task (e.g. Celery)
            if file.filename.lower().endswith('.pdf'):
                try:
                    vector_service.ingest_document(file_path, session_id)
                except Exception as e:
                    print(f"❌ Ingestion failed for {file.filename}: {e}")
            
            # Here we just return the metadata to the frontend.
            # In a real app, you might parse the doc, chunk it, and save to ChromaDB.
            saved_sources.append({
                'id': unique_name,
                'name': file.filename,
                'size': os.path.getsize(file_path)
            })

    return jsonify({
        'message': 'Files successfully uploaded',
        'sessionId': session_id,
        'sources': saved_sources
    })
