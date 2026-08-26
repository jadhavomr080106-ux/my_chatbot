from flask import Flask, render_template, request, jsonify
from openai import OpenAI
from werkzeug.utils import secure_filename
import os

app = Flask(__name__)

client = OpenAI()

# =========================================================
# SETTINGS
# =========================================================

MODEL = "gpt-5.4-mini"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "documents")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB


# =========================================================
# VECTOR STORE
# =========================================================

VECTOR_STORE_FILE = os.path.join(
    BASE_DIR,
    "vector_store_id.txt"
)


def get_vector_store():

    # Reuse an existing vector store created by this app
    if os.path.exists(VECTOR_STORE_FILE):

        with open(
            VECTOR_STORE_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            vector_store_id = f.read().strip()

        if vector_store_id:

            try:

                store = client.vector_stores.retrieve(
                    vector_store_id
                )

                return store.id

            except Exception:

                pass


    # Create a completely new EMPTY vector store
    store = client.vector_stores.create(
        name="My AI Study Assistant Library"
    )

    with open(
        VECTOR_STORE_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(store.id)

    return store.id


VECTOR_STORE_ID = get_vector_store()


# =========================================================
# HOME PAGE
# =========================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )


# =========================================================
# UPLOAD FILE
# =========================================================

@app.route("/upload", methods=["POST"])
def upload_file():

    if "file" not in request.files:

        return jsonify({
            "error": "No file was selected."
        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({
            "error": "No file was selected."
        }), 400


    filename = secure_filename(
        file.filename
    )


    if not filename:

        return jsonify({
            "error": "Invalid filename."
        }), 400


    local_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        filename
    )


    try:

        # Save local copy
        file.save(local_path)


        # Upload to OpenAI
        with open(
            local_path,
            "rb"
        ) as f:

            uploaded_file = client.files.create(
                file=f,
                purpose="assistants"
            )


        # Add to our vector store
        vector_file = (
            client.vector_stores.files.create_and_poll(
                vector_store_id=VECTOR_STORE_ID,
                file_id=uploaded_file.id
            )
        )


        if vector_file.status != "completed":

            return jsonify({
                "error": (
                    "The file was uploaded, but processing "
                    "did not finish. "
                    f"Status: {vector_file.status}"
                )
            }), 500


        return jsonify({

            "message":
                f"{filename} uploaded successfully.",

            "filename":
                filename,

            "file_id":
                uploaded_file.id

        })


    except Exception as e:

        return jsonify({
            "error": str(e)
        }), 500


# =========================================================
# LIST FILES
# =========================================================

@app.route("/files", methods=["GET"])
def list_files():

    try:

        result = client.vector_stores.files.list(
            vector_store_id=VECTOR_STORE_ID
        )


        files = []


        for item in result.data:

            try:

                file_info = client.files.retrieve(
                    item.id
                )


                files.append({

                    "id":
                        item.id,

                    "filename":
                        file_info.filename,

                    "status":
                        item.status

                })


            except Exception:

                files.append({

                    "id":
                        item.id,

                    "filename":
                        item.id,

                    "status":
                        item.status

                })


        return jsonify({
            "files": files
        })


    except Exception as e:

        return jsonify({
            "error": str(e)
        }), 500


# =========================================================
# DELETE FILE
# =========================================================

@app.route(
    "/delete-file",
    methods=["POST"]
)
def delete_file():

    data = request.get_json(
        silent=True
    ) or {}


    file_id = data.get(
        "file_id"
    )


    if not file_id:

        return jsonify({
            "error":
                "File ID is required."
        }), 400


    try:

        client.vector_stores.files.delete(
            vector_store_id=VECTOR_STORE_ID,
            file_id=file_id
        )


        return jsonify({

            "message":
                "File removed successfully."

        })


    except Exception as e:

        return jsonify({
            "error": str(e)
        }), 500


# =========================================================
# SEARCH FILES FIRST
# =========================================================

def search_files(question):

    prompt = f"""
You are a file-first study assistant.

The user's uploaded files are the PRIMARY source.

FIRST search the uploaded files using file search.

Rules:

1. Search the uploaded files before answering.
2. Use information from the uploaded files whenever available.
3. Do not use general knowledge in this step.
4. Do not use the internet in this step.
5. If the files contain enough information to answer,
   provide the answer from the files.
6. If the files do not contain enough information,
   return EXACTLY:

__NO_FILE_ANSWER__

Question:
{question}
"""


    response = client.responses.create(

        model=MODEL,

        input=prompt,

        tools=[
            {
                "type":
                    "file_search",

                "vector_store_ids":
                    [VECTOR_STORE_ID]
            }
        ]

    )


    return response


# =========================================================
# WEB SEARCH
# =========================================================

def search_web(question):

    prompt = f"""
The user's uploaded files were searched first.

They did not contain enough information to answer the
question.

Now use web search.

Rules:

1. Search the internet for the answer.
2. Prefer reliable and authoritative sources.
3. Do not pretend the answer came from the uploaded files.
4. Clearly indicate that web information was used.
5. Give a useful and understandable answer.

Question:
{question}
"""


    response = client.responses.create(

        model=MODEL,

        input=prompt,

        tools=[
            {
                "type":
                    "web_search"
            }
        ]

    )


    return response


# =========================================================
# CHAT
# =========================================================

@app.route(
    "/chat",
    methods=["POST"]
)
def chat():

    data = request.get_json(
        silent=True
    ) or {}


    message = data.get(
        "message",
        ""
    ).strip()


    if not message:

        return jsonify({

            "error":
                "Please enter a message."

        }), 400


    try:

        # =================================================
        # SUMMARY
        # =================================================

        if message.lower() == "/summary":

            prompt = """
Search the uploaded files first.

Create a study summary using ONLY information
found in the uploaded files.

Include important:

- definitions
- formulas
- conditions
- concepts
- examples when available

Do not use web search.
Use simple exam-oriented language.
"""


            response = client.responses.create(

                model=MODEL,

                input=prompt,

                tools=[
                    {
                        "type":
                            "file_search",

                        "vector_store_ids":
                            [VECTOR_STORE_ID]
                    }
                ]

            )


            return jsonify({

                "answer":
                    response.output_text,

                "source":
                    "files"

            })


        # =================================================
        # QUIZ
        # =================================================

        if message.lower() == "/quiz":

            prompt = """
Search the uploaded files first.

Create a study quiz using ONLY information
found in the uploaded files.

Give 10 questions.

Mix:

- conceptual questions
- definition questions
- numerical/application questions when supported

Do not give answers immediately.

Do not use web search.
"""


            response = client.responses.create(

                model=MODEL,

                input=prompt,

                tools=[
                    {
                        "type":
                            "file_search",

                        "vector_store_ids":
                            [VECTOR_STORE_ID]
                    }
                ]

            )


            return jsonify({

                "answer":
                    response.output_text,

                "source":
                    "files"

            })


        # =================================================
        # NORMAL QUESTION
        # =================================================

        file_response = search_files(
            message
        )


        file_answer = (
            file_response.output_text.strip()
        )


        # File contains the answer
        if "__NO_FILE_ANSWER__" not in file_answer:

            return jsonify({

                "answer":
                    file_answer,

                "source":
                    "files"

            })


        # File does not contain enough information
        web_response = search_web(
            message
        )


        return jsonify({

            "answer":
                web_response.output_text,

            "source":
                "web"

        })


    except Exception as e:

        return jsonify({

            "error":
                str(e)

        }), 500


# =========================================================
# NEW CHAT
# =========================================================

@app.route(
    "/new-chat",
    methods=["POST"]
)
def new_chat():

    return jsonify({

        "message":
            "New chat started."

    })


# =========================================================
# START SERVER
# =========================================================

if __name__ == "__main__":

    print()
    print("==========================================")
    print("       MY AI STUDY ASSISTANT")
    print("==========================================")
    print()

    print("Vector Store:")
    print(VECTOR_STORE_ID)

    print()

    print("Open on this PC:")
    print("http://127.0.0.1:5000")

    print()

    print("The server is available on your local network.")

    print()


    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )