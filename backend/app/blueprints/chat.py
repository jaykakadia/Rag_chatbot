from flask import Blueprint, request, jsonify
from app.services.vector_service import VectorService

chat_bp = Blueprint('chat', __name__)
vector_service = VectorService()

@chat_bp.route('/api/chat', methods=['POST'])
def chat():
    """
    Accepts a chat message via JSON.
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Invalid JSON payload'}), 400

    session_id = data.get('sessionId', '')
    message = data.get('message', '')
    sources = data.get('sources', [])

    if not message:
        return jsonify({'error': 'Message is required'}), 400

    # Use VectorService to retrieve context and generate response
    try:
        reply = vector_service.generate_response(message, session_id, sources)
        print(f"✅ Chat response generated successfully")
        print(f"✅ Chat response: {reply}")
        reply = reply[0]['text']
        print(f"✅ Chat response after processing: {reply}")
    except Exception as e:
        print(f"❌ Chat processing failed: {e}")
        reply = "Sorry, I encountered an error while processing your request."

    return jsonify({
        'reply': reply,
        'session_id': session_id
    })
