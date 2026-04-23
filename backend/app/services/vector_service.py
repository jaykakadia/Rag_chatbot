import os
import json
from typing import List
from flask import current_app
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from langchain_core.messages import HumanMessage
from unstructured.partition.pdf import partition_pdf
from unstructured.chunking.title import chunk_by_title
from dotenv import load_dotenv

load_dotenv()

class VectorService:
    def __init__(self, persist_directory=None):
        self._persist_directory = persist_directory
        self.embedding_model = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")
        self.llm = ChatGoogleGenerativeAI(model="gemini-3-flash-preview", temperature=0)

    @property
    def persist_directory(self):
        if self._persist_directory:
            return self._persist_directory
        return current_app.config.get('CHROMA_STORE_PATH', 'chroma_store')

    def ingest_document(self, file_path: str, session_id: str):
        """
        Parses a PDF, chunks it, and adds it to the ChromaDB collection for a specific session.
        """
        print(f"🚀 Starting ingestion for: {file_path} (Session: {session_id})")
        
        # 1. Partition the document
        elements = partition_pdf(
            filename=file_path,
            strategy="hi_res",
            infer_table_structure=True,
            extract_image_block_types=["Image"],
            extract_image_block_to_payload=True
        )

        # 2. Chunk by title
        chunks = chunk_by_title(
            elements,
            max_characters=3000,
            new_after_n_chars=2400,
            combine_text_under_n_chars=500
        )

        # 3. Create LangChain Documents with AI summaries for tables/images
        langchain_docs = []
        for i, chunk in enumerate(chunks):
            content_data = self._separate_content_types(chunk)
            
            # Create AI-enhanced summary if chunk has tables/images
            if content_data['tables'] or content_data['images']:
                enhanced_content = self._create_ai_enhanced_summary(
                    content_data['text'],
                    content_data['tables'],
                    content_data['images']
                )
            else:
                enhanced_content = content_data['text']

            doc = Document(
                page_content=enhanced_content,
                metadata={
                    "session_id": session_id,
                    "source_name": os.path.basename(file_path),
                    "original_content": json.dumps({
                        "raw_text": content_data['text'],
                        "tables_html": content_data['tables'],
                        "images_base64": content_data['images']
                    })
                }
            )
            langchain_docs.append(doc)

        # 4. Add to ChromaDB
        # We use the session_id as a filter to keep data isolated
        vectorstore = Chroma.from_documents(
            documents=langchain_docs,
            embedding=self.embedding_model,
            persist_directory=self.persist_directory,
            collection_name="session_docs"
        )
        
        print(f"✅ Ingestion complete for {file_path}. Added {len(langchain_docs)} chunks.")
        return True

    def query_context(self, query: str, session_id: str, source_ids: List[str] = None) -> List[Document]:
        """
        Retrieves relevant context from ChromaDB for a specific session.
        """
        vectorstore = Chroma(
            persist_directory=self.persist_directory,
            embedding_function=self.embedding_model,
            collection_name="session_docs"
        )
        
        # Filter by session_id to ensure isolation
        filter_dict = {"session_id": session_id}
        
        # Optionally filter by specific source names (source_ids in our frontend match unique filenames)
        # Note: In a real app, we'd use more complex filters if needed
        
        retriever = vectorstore.as_retriever(
            search_kwargs={"k": 5, "filter": filter_dict}
        )
        
        return retriever.invoke(query)

    def _separate_content_types(self, chunk):
        content_data = {
            'text': chunk.text,
            'tables': [],
            'images': []
        }
        if hasattr(chunk, 'metadata') and hasattr(chunk.metadata, 'orig_elements'):
            for element in chunk.metadata.orig_elements:
                element_type = type(element).__name__
                if element_type == 'Table':
                    table_html = getattr(element.metadata, 'text_as_html', element.text)
                    content_data['tables'].append(table_html)
                elif element_type == 'Image':
                    if hasattr(element, 'metadata') and hasattr(element.metadata, 'image_base64'):
                        content_data['images'].append(element.metadata.image_base64)
        return content_data

    def _create_ai_enhanced_summary(self, text: str, tables: List[str], images: List[str]) -> str:
        prompt_text = f"You are creating a searchable description for document retrieval.\n\nTEXT:\n{text}\n\n"
        if tables:
            prompt_text += "TABLES:\n"
            for i, table in enumerate(tables):
                prompt_text += f"Table {i+1}:\n{table}\n\n"
        
        message_content = [{"type": "text", "text": prompt_text + "Generate a detailed, searchable summary of the content above, focusing on key facts and data points."}]
        for img_b64 in images:
            message_content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}})
            
        message = HumanMessage(content=message_content)
        try:
            response = self.llm.invoke([message])
            return response.content
        except Exception as e:
            print(f"⚠️ AI Summary failed: {e}")
            return text

    def generate_response(self, query: str, session_id: str, source_ids: List[str] = None) -> str:
        """
        Retrieves context and generates a final answer using Gemini.
        """
        # 1. Retrieve context
        docs = self.query_context(query, session_id, source_ids)
        
        if not docs:
            return "I don't have any uploaded documents for this session to provide an answer. Please upload a PDF first."

        # 2. Build the multimodal prompt
        prompt_text = f"""Based on the following document context, please answer this question: {query}

--- CONTEXT ---
"""
        message_content = []
        all_images = []

        for i, doc in enumerate(docs):
            prompt_text += f"\n--- Document Chunk {i+1} ---\n"
            prompt_text += f"CONTENT: {doc.page_content}\n"
            
            # Add original raw text and tables from metadata
            if "original_content" in doc.metadata:
                orig = json.loads(doc.metadata["original_content"])
                if orig.get("tables_html"):
                    prompt_text += "TABLES:\n" + "\n".join(orig["tables_html"]) + "\n"
                if orig.get("images_base64"):
                    all_images.extend(orig["images_base64"])

        prompt_text += "\n--- END CONTEXT ---\n\nANSWER:"
        
        message_content.append({"type": "text", "text": prompt_text})
        
        # Add unique images (limit to top 5 to avoid token limits/overload)
        unique_images = list(set(all_images))[:5]
        for img_b64 in unique_images:
            message_content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}})

        # 3. Get response from Gemini
        message = HumanMessage(content=message_content)
        try:
            response = self.llm.invoke([message])
            return response.content
        except Exception as e:
            print(f"❌ Gemini generation failed: {e}")
            return "Sorry, I encountered an error while generating the response from Gemini."
