from flask import Flask, render_template, request, jsonify
from openai import OpenAI
from werkzeug.utils import secure_filename
import os
import json
import uuid
from datetime import datetime

app = Flask(__name__)

# =========================================================
# OPENAI
# =========================================================

client = OpenAI()

MODEL = "gpt-5.4-mini"


# =========================================================
# PATHS
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(
    BASE_DIR,
    "documents"
)

os.makedirs(
    UPLOAD_FOLDER,
    exist_ok=True
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

app.config["MAX_CONTENT_LENGTH"] = (
    50 * 1024 * 1024
)


# =========================================================
# VECTOR STORE
# =========================================================

VECTOR_STORE_FILE = os.path.join(
    BASE_DIR,
    "vector_store_id.txt"
)


def get_vector_store():

    # Reuse existing vector store
    if os.path.exists(VECTOR_STORE_FILE):

        try:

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

        except Exception:

            pass


    # Create new vector store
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
# CHAT HISTORY
# =========================================================

CHAT_HISTORY_FILE = os.path.join(
    BASE_DIR,
    "chat_history.json"
)


def load_chat_history():

    if not os.path.exists(
        CHAT_HISTORY_FILE
    ):

        return {}

    try:

        with open(
            CHAT_HISTORY_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            data = json.load(f)

        if isinstance(data, dict):

            return data

    except Exception:

        pass

    return {}


def save_chat_history(history):

    temporary_file = (
        CHAT_HISTORY_FILE + ".tmp"
    )

    with open(
        temporary_file,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            history,
            f,
            ensure_ascii=False,
            indent=2
        )

    os.replace(
        temporary_file,
        CHAT_HISTORY_FILE
    )


def create_chat():

    chat_id = str(
        uuid.uuid4()
    )

    now = datetime.now().isoformat()

    history = load_chat_history()

    history[chat_id] = {

        "id": chat_id,

        "title": "New Chat",

        "created_at": now,

        "updated_at": now,

        "messages": []

    }

    save_chat_history(
        history
    )

    return history[chat_id]


def save_message(
    chat_id,
    role,
    content,
    source=""
):

    history = load_chat_history()

    if chat_id not in history:

        now = datetime.now().isoformat()

        history[chat_id] = {

            "id": chat_id,

            "title": "New Chat",

            "created_at": now,

            "updated_at": now,

            "messages": []

        }


    history[chat_id]["messages"].append({

        "role": role,

        "content": content,

        "source": source,

        "timestamp":
            datetime.now().isoformat()

    })


    # Create title from first user question
    if (
        role == "user"
        and
        history[chat_id]["title"] == "New Chat"
    ):

        title = content.strip()

        if len(title) > 45:

            title = (
                title[:45].rstrip()
                + "..."
            )

        history[chat_id]["title"] = title


    history[chat_id]["updated_at"] = (
        datetime.now().isoformat()
    )

    save_chat_history(
        history
    )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )


# =========================================================
# CHAT HISTORY
# =========================================================

@app.route(
    "/chats",
    methods=["GET"]
)
def list_chats():

    try:

        history = load_chat_history()

        chats = []

        for chat in history.values():

            chats.append({

                "id":
                    chat.get("id"),

                "title":
                    chat.get(
                        "title",
                        "New Chat"
                    ),

                "created_at":
                    chat.get(
                        "created_at",
                        ""
                    ),

                "updated_at":
                    chat.get(
                        "updated_at",
                        ""
                    )

            })


        chats.sort(
            key=lambda x:
                x.get(
                    "updated_at",
                    ""
                ),
            reverse=True
        )


        return jsonify({

            "chats": chats

        })

    except Exception as e:

        return jsonify({

            "error": str(e)

        }), 500


# =========================================================
# GET ONE CHAT
# =========================================================

@app.route(
    "/chat/<chat_id>",
    methods=["GET"]
)
def get_chat(chat_id):

    try:

        history = load_chat_history()

        chat = history.get(
            chat_id
        )

        if not chat:

            return jsonify({

                "error":
                    "Chat not found."

            }), 404


        return jsonify({

            "chat": chat

        })

    except Exception as e:

        return jsonify({

            "error": str(e)

        }), 500


# =========================================================
# CREATE NEW CHAT
# =========================================================

@app.route(
    "/new-chat",
    methods=["POST"]
)
def new_chat():

    try:

        chat = create_chat()

        return jsonify({

            "message":
                "New chat started.",

            "chat": chat

        })

    except Exception as e:

        return jsonify({

            "error": str(e)

        }), 500


# =========================================================
# DELETE CHAT
# =========================================================

@app.route(
    "/delete-chat",
    methods=["POST"]
)
def delete_chat():

    data = request.get_json(
        silent=True
    ) or {}

    chat_id = data.get(
        "chat_id"
    )

    if not chat_id:

        return jsonify({

            "error":
                "Chat ID is required."

        }), 400


    try:

        history = load_chat_history()

        if chat_id not in history:

            return jsonify({

                "error":
                    "Chat not found."

            }), 404


        del history[chat_id]

        save_chat_history(
            history
        )


        return jsonify({

            "message":
                "Chat deleted successfully."

        })

    except Exception as e:

        return jsonify({

            "error": str(e)

        }), 500


# =========================================================
# UPLOAD FILE
# =========================================================

@app.route(
    "/upload",
    methods=["POST"]
)
def upload_file():

    if "file" not in request.files:

        return jsonify({

            "error":
                "No file was selected."

        }), 400


    file = request.files["file"]


    if file.filename == "":

        return jsonify({

            "error":
                "No file was selected."

        }), 400


    filename = secure_filename(
        file.filename
    )


    if not filename:

        return jsonify({

            "error":
                "Invalid filename."

        }), 400


    local_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        filename
    )


    try:

        # Save local copy
        file.save(
            local_path
        )


        # Upload to OpenAI
        with open(
            local_path,
            "rb"
        ) as f:

            uploaded_file = (
                client.files.create(

                    file=f,

                    purpose="assistants"

                )
            )


        # Add to vector store
        vector_file = (
            client.vector_stores.files
            .create_and_poll(

                vector_store_id=
                    VECTOR_STORE_ID,

                file_id=
                    uploaded_file.id

            )
        )


        if vector_file.status != "completed":

            return jsonify({

                "error":
                    (
                        "The file was uploaded, "
                        "but processing did not finish. "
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

@app.route(
    "/files",
    methods=["GET"]
)
def list_files():

    try:

        result = (
            client.vector_stores.files.list(
                vector_store_id=
                    VECTOR_STORE_ID
            )
        )


        files = []


        for item in result.data:

            try:

                file_info = (
                    client.files.retrieve(
                        item.id
                    )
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

            vector_store_id=
                VECTOR_STORE_ID,

            file_id=
                file_id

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

def search_web(
    question,
    previous_messages=None
):

    previous_messages = (
        previous_messages or []
    )


    history_text = ""


    for message in previous_messages[-10:]:

        role = message.get(
            "role",
            ""
        )

        content = message.get(
            "content",
            ""
        )

        if role in (
            "user",
            "assistant"
        ):

            history_text += (
                f"{role.upper()}: "
                f"{content}\n\n"
            )


    prompt = f"""
You are an AI study assistant.

The user's uploaded files were searched first,
but they did not contain enough information.

Now use web search.

Rules:

1. Search the internet for the answer.
2. Prefer reliable and authoritative sources.
3. Do not pretend the answer came from the uploaded files.
4. Clearly indicate that web information was used.
5. Use the previous conversation when it helps understand
   what the user is asking.
6. Give a useful and understandable answer.

Previous conversation:

{history_text}

Current question:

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
# BUILD CONVERSATION CONTEXT
# =========================================================

def get_previous_messages(
    chat_id
):

    history = load_chat_history()

    chat = history.get(
        chat_id
    )

    if not chat:

        return []


    return chat.get(
        "messages",
        []
    )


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


    chat_id = data.get(
        "chat_id"
    )


    if not message:

        return jsonify({

            "error":
                "Please enter a message."

        }), 400


    try:

        # -------------------------------------------------
        # Get or create chat
        # -------------------------------------------------

        history = load_chat_history()


        if (
            not chat_id
            or
            chat_id not in history
        ):

            new_chat_data = create_chat()

            chat_id = new_chat_data["id"]


        # -------------------------------------------------
        # Get previous conversation BEFORE saving
        # -------------------------------------------------

        previous_messages = (
            get_previous_messages(
                chat_id
            )
        )


        # -------------------------------------------------
        # Save user's message
        # -------------------------------------------------

        save_message(

            chat_id,

            "user",

            message

        )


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


            answer = response.output_text


            save_message(

                chat_id,

                "assistant",

                answer,

                "files"

            )


            return jsonify({

                "answer":
                    answer,

                "source":
                    "files",

                "chat_id":
                    chat_id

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


            answer = response.output_text


            save_message(

                chat_id,

                "assistant",

                answer,

                "files"

            )


            return jsonify({

                "answer":
                    answer,

                "source":
                    "files",

                "chat_id":
                    chat_id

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


        # -------------------------------------------------
        # File contains answer
        # -------------------------------------------------

        if "__NO_FILE_ANSWER__" not in file_answer:

            answer = file_answer


            save_message(

                chat_id,

                "assistant",

                answer,

                "files"

            )


            return jsonify({

                "answer":
                    answer,

                "source":
                    "files",

                "chat_id":
                    chat_id

            })


        # -------------------------------------------------
        # File does not contain enough information
        # -------------------------------------------------

        web_response = search_web(

            message,

            previous_messages

        )


        answer = (
            web_response.output_text
        )


        save_message(

            chat_id,

            "assistant",

            answer,

            "web"

        )


        return jsonify({

            "answer":
                answer,

            "source":
                "web",

            "chat_id":
                chat_id

        })


    except Exception as e:

        return jsonify({

            "error": str(e)

        }), 500


# =========================================================
# START SERVER
# =========================================================

if __name__ == "__main__":

    port = int(
        os.environ.get(
            "PORT",
            5000
        )
    )


    print()
    print("==========================================")
    print("       MY AI STUDY ASSISTANT")
    print("==========================================")
    print()

    print("Vector Store:")
    print(VECTOR_STORE_ID)

    print()

    print("Port:")
    print(port)

    print()

    app.run(

        host="0.0.0.0",

        port=port

    )