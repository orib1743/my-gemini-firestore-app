import firebase_admin
from firebase_admin import credentials, firestore, auth
import google.generativeai as genai
import os
import sys
from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

load_dotenv()

try:
    cred = credentials.Certificate(
        r'C:\Users\אורי בראל\PycharmProjects\GEMINI_APP\airy-ripple-471711-i5-f6e45a5871fc.json')
    firebase_admin.initialize_app(cred)
except ValueError:
    pass

db = firestore.client()

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
if not GEMINI_API_KEY:
    print("Error: GEMINI_API_KEY environment variable is not set.", file=sys.stderr)
    sys.exit(1)

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("models/gemini-1.5-flash")

SCOPES = ['https://www.googleapis.com/auth/userinfo.email', 'https://www.googleapis.com/auth/userinfo.profile',
          'openid']


def get_user_data():
    client_secrets_file = 'client_secrets.json'
    if not os.path.exists(client_secrets_file):
        raise FileNotFoundError(f"Missing {client_secrets_file}. You must create it with your OAuth credentials.")

    flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, scopes=SCOPES)
    creds = flow.run_local_server(port=0)

    service = build('oauth2', 'v2', credentials=creds)
    user_info = service.userinfo().get().execute()

    email = user_info['email']
    name = user_info['name']

    print(f"Authentication successful! Logged in as {name} ({email})")
    return email, name


def get_next_index(user_email):
    doc_ref = db.collection('users').document(user_email)
    doc = doc_ref.get()

    if doc.exists:
        data = doc.to_dict()
        current_index = data.get('last_index', 0)
    else:
        current_index = 0
        doc_ref.set({'last_index': 0})

    new_index = current_index + 1
    doc_ref.update({'last_index': new_index})
    return new_index


def save_query_and_response(user_email, user_name, user_query, ai_response):
    queries_collection = db.collection('queries')

    index = get_next_index(user_email)

    doc_ref = queries_collection.document(f'{user_email}_{index}')
    doc_ref.set({
        'user_email': user_email,
        'user_name': user_name,
        'index': index,
        'question': user_query,
        'answer': ai_response,
        'title': '',
        'timestamp': firestore.SERVER_TIMESTAMP
    })
    print(f"Query saved with index: {index}")


def list_queries(user_email):
    queries_collection = db.collection('queries')
    docs = queries_collection.where('user_email', '==', user_email).order_by('index').stream()

    print("\n--- Your Queries ---")
    is_empty = True
    for doc in docs:
        data = doc.to_dict()
        print(f"Index: {data['index']} | Title: {data.get('title', 'N/A')}")
        is_empty = False

    if is_empty:
        print("You have no saved queries.")
    print("--------------------\n")


def retrieve_query(user_email, index):
    queries_collection = db.collection('queries')
    doc_ref = queries_collection.document(f'{user_email}_{index}')
    doc = doc_ref.get()

    if doc.exists:
        data = doc.to_dict()
        print("\n--- Retrieved Query ---")
        print(f"Index: {data['index']}")
        print(f"Title: {data.get('title', 'N/A')}")
        print(f"Question: {data['question']}")
        print(f"Answer: {data['answer']}")
        print("-----------------------\n")
    else:
        print(f"No query found with index {index} for your user.")


def main():
    print("Welcome to the Gemini AI Project App!")
    user_email, user_name = get_user_data()

    while True:
        user_input = input("Enter your question or a command (list, retrieve <index>, exit): ")

        if user_input.lower() == 'exit':
            print("Exiting application. Goodbye!")
            break
        elif user_input.lower() == 'list':
            list_queries(user_email)
        elif user_input.lower().startswith('retrieve '):
            try:
                index = int(user_input.split(' ')[1])
                retrieve_query(user_email, index)
            except (IndexError, ValueError):
                print("Invalid 'retrieve' command. Please use 'retrieve <index>'.")
        else:
            try:
                response = model.generate_content(user_input)
                ai_answer = response.text
                print("\nAI Response:")
                print(ai_answer)
                print("-" * 20)
                save_query_and_response(user_email, user_name, user_input, ai_answer)
            except Exception as e:
                print(f"An error occurred: {e}")


if __name__ == "__main__":
    main()