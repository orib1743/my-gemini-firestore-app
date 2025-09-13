import functions_framework
import firebase_admin
from firebase_admin import firestore
import google.generativeai as genai
import os

firebase_admin.initialize_app()
db = firestore.client()

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is not set in environment variables.")

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("models/gemini-1.5-flash")

@functions_framework.cloud_event
def generate_title_from_query(cloud_event):
    data = cloud_event.data
    new_value = data.get("newValue")

    if not new_value or not new_value.get("fields"):
        return

    document_path = new_value["name"]
    question_field = new_value["fields"].get("question", {})
    if question_field:
        question = question_field.get("stringValue")
    else:
        return

    prompt = f"צור כותרת קצרה מאוד (עד 5 מילים) לשאלה הבאה: {question}"
    try:
        response = model.generate_content(prompt)
        title = response.text.strip()
    except Exception as e:
        print(f"Error generating title with Gemini: {e}")
        title = "כותרת אוטומטית"

    try:
        doc_ref = db.document(document_path)
        doc_ref.update({"title": title})
        print(f"Document {document_path} updated with title: {title}")
    except Exception as e:
        print(f"Error updating document in Firestore: {e}")