import os

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import streamlit as st
import torch
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from PyPDF2 import PdfReader
from transformers import AutoModelForCausalLM, AutoTokenizer

from htmlTemplates import bot_template, css, user_template

MODEL_FILE = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def get_pdf_text(pdf_docs):
    text = ""
    for pdf in pdf_docs:
        pdf_reader = PdfReader(pdf)
        for page in pdf_reader.pages:
            page_text = page.extract_text() or ""
            text += page_text + "\n"
    return text.strip()


def get_text_chunks(text):
    text_splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", ". ", " ", ""],
        chunk_size=800,
        chunk_overlap=150,
        length_function=len,
    )
    return text_splitter.split_text(text)


def model_path():
    local_path = os.path.join(os.path.dirname(__file__), "models", MODEL_FILE)
    if os.path.exists(local_path) and os.path.getsize(local_path) > 100_000_000:
        return local_path
    fallback = os.path.join(
        os.path.expanduser("~"),
        "Projects",
        "ask-multiple-pdfs",
        "models",
        MODEL_FILE,
    )
    if os.path.exists(fallback) and os.path.getsize(fallback) > 100_000_000:
        return fallback
    raise FileNotFoundError(
        f"Put {MODEL_FILE} in the models folder next to app.py."
    )


@st.cache_resource(show_spinner=False)
def get_embeddings():
    return HuggingFaceEmbeddings(model_name=EMBED_MODEL)


@st.cache_resource(show_spinner=False)
def get_llm():
    path = model_path()
    folder = os.path.dirname(path)
    filename = os.path.basename(path)
    tokenizer = AutoTokenizer.from_pretrained(folder, gguf_file=filename)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(folder, gguf_file=filename)
    model.eval()
    return tokenizer, model


def get_vectorstore(text_chunks):
    embeddings = get_embeddings()
    return FAISS.from_texts(texts=text_chunks, embedding=embeddings)


def build_prompt(tokenizer, question, context, chat_history):
    messages = [
        {
            "role": "system",
            "content": (
                "You answer questions about the user's PDFs. "
                "Use only the excerpts provided. "
                "If the excerpts do not contain the answer, say you cannot find it in the documents. "
                "Be concise and do not invent facts."
            ),
        }
    ]
    for message in (chat_history or [])[-4:]:
        messages.append(message)
    messages.append(
        {
            "role": "user",
            "content": f"PDF excerpts:\n{context}\n\nQuestion: {question}",
        }
    )
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )


def answer_question(vectorstore, question, chat_history):
    tokenizer, model = get_llm()
    docs = vectorstore.similarity_search(question, k=4)
    context = "\n\n".join(doc.page_content for doc in docs)
    if len(context) > 2500:
        context = context[:2500]
    prompt = build_prompt(tokenizer, question, context, chat_history)
    inputs = tokenizer(prompt, return_tensors="pt")
    inputs = {key: value.to(model.device) for key, value in inputs.items()}
    with torch.no_grad():
        output = model.generate(
            **inputs,
            max_new_tokens=200,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
        )
    new_tokens = output[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


def render_history(chat_history):
    for message in chat_history or []:
        template = user_template if message["role"] == "user" else bot_template
        st.write(
            template.replace("{{MSG}}", message["content"]),
            unsafe_allow_html=True,
        )


def main():
    st.set_page_config(page_title="Chat with multiple PDFs", page_icon=":books:")
    st.write(css, unsafe_allow_html=True)

    if "vectorstore" not in st.session_state:
        st.session_state.vectorstore = None
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    st.header("Chat with multiple PDFs :books:")
    st.caption("Runs on this computer. No API key needed.")

    with st.form("ask", clear_on_submit=True):
        user_question = st.text_input("Ask a question about your documents:")
        submitted = st.form_submit_button("Ask")

    if submitted:
        if not user_question:
            st.warning("Type a question first.")
        elif st.session_state.vectorstore is None:
            st.warning("Upload your PDFs and click Process before asking a question.")
        else:
            with st.spinner("Thinking"):
                answer = answer_question(
                    st.session_state.vectorstore,
                    user_question,
                    st.session_state.chat_history,
                )
            st.session_state.chat_history.append(
                {"role": "user", "content": user_question}
            )
            st.session_state.chat_history.append(
                {"role": "assistant", "content": answer}
            )

    render_history(st.session_state.chat_history)

    with st.sidebar:
        st.subheader("Your documents")
        st.write(
            "The first Process loads a local model. "
            "That can take about a minute. After that, questions stay on this PC."
        )
        pdf_docs = st.file_uploader(
            "Upload your PDFs here and click on 'Process'",
            accept_multiple_files=True,
            type=["pdf"],
        )
        if st.button("Process"):
            if not pdf_docs:
                st.warning("Add at least one PDF first.")
            else:
                with st.spinner("Processing"):
                    raw_text = get_pdf_text(pdf_docs)
                    if not raw_text:
                        st.error(
                            "No text could be read from those PDFs. "
                            "Scanned image-only PDFs need a text layer."
                        )
                    else:
                        text_chunks = get_text_chunks(raw_text)
                        st.session_state.vectorstore = get_vectorstore(text_chunks)
                        st.session_state.chat_history = []
                        get_llm()
                        st.success(
                            f"Ready. Split the PDFs into {len(text_chunks)} chunks."
                        )


if __name__ == "__main__":
    main()
