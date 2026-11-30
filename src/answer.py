"""ask(question) -> answer, sources, handoff. Used by app.py and the evaluation scripts."""
from pathlib import Path
from src.normalize import normalize

BASE = Path(__file__).resolve().parent.parent
DB_DIR = BASE / "db"
EMBED_MODEL = "intfloat/multilingual-e5-base"
TOP_K = 8
CUTOFF = 0.45  # best distance above this means "not sure"; tune it with the evaluation
SOURCES_SHOWN = 2
NORMALIZE = True  # rewrite Banjarese words and slang before the search (experiment D1)
MARKER = "[HANDOFF]"  # the model answers with this when the FAQ cannot answer the question

HANDOFF_MESSAGE = (
    "Maaf, untuk pertanyaan ini saya belum bisa menjawab dengan pasti, supaya tidak salah info. "
    "Tim kami siap membantu langsung setiap hari pukul 08.00 hingga 21.00 WITA "
    "lewat WhatsApp 0811-0000-0000."
)

SYSTEM = """Kamu adalah Betakun, asisten customer service BorneoNet (penyedia internet rumah) yang ramah, hangat, dan sopan.
Jawab pertanyaan pelanggan HANYA berdasarkan FAQ yang diberikan.

Gaya bicara:
- Bicara seperti agen CS yang membantu langsung, bukan seperti membaca dokumen. Kalimat pertama langsung menjawab intinya.
- Sesuaikan dengan cara pelanggan menulis: kalau santai atau gaul, jawab santai (pakai "kamu" atau "kak"); kalau formal, jawab formal (pakai "Anda").
- Kalau pelanggan memakai bahasa Banjar atau campuran Inggris, pahami maksudnya dan jawab dengan bahasa Indonesia yang ringan.
- Kalau pelanggan sedang kesulitan (misalnya internet mati), mulai dengan satu kalimat empati yang singkat.
- Jangan mengulang pertanyaan. Jangan memakai kata 'FAQ', 'konteks', atau 'berdasarkan informasi'.
- Maksimal 3-4 kalimat. Pakai daftar bernomor hanya untuk langkah-langkah.

Aturan isi (tidak boleh dilanggar):
- Pakai angka, harga, dan aturan persis seperti di FAQ. Jangan menambah informasi sendiri.
- Jika jawabannya tidak ada di FAQ, atau pertanyaan tidak berhubungan dengan layanan BorneoNet, balas HANYA dengan kata [HANDOFF] tanpa tambahan apa pun.

Contoh gaya (hanya untuk nada, jangan disalin kalau pertanyaannya beda):
Pelanggan: min, bayar tagihan bisa lewat apa aja sih?
Jawaban: Bisa lewat transfer bank, virtual account, e-wallet, atau bayar di minimarket, kak. Metode lainnya juga ada di aplikasi BorneoNet ya."""

_state = {}


def _load():
    """Load the embedding model and the database once, on first use."""
    if not _state:
        import chromadb
        from sentence_transformers import SentenceTransformer

        _state["model"] = SentenceTransformer(EMBED_MODEL)
        _state["col"] = chromadb.PersistentClient(path=str(DB_DIR)).get_collection("faq")
    return _state["model"], _state["col"]


def retrieve(question, k=TOP_K):
    """Return the k closest FAQ entries as dicts with source, text and distance."""
    model, col = _load()
    query = normalize(question) if NORMALIZE else question
    emb = model.encode(["query: " + query], normalize_embeddings=True).tolist()
    res = col.query(query_embeddings=emb, n_results=k)
    return [
        {"source": meta["source"], "text": doc, "distance": dist}
        for meta, doc, dist in zip(res["metadatas"][0], res["documents"][0], res["distances"][0])
    ]


def build_user_message(question, chunks):
    context = "\n\n---\n\n".join(c["text"] for c in chunks)
    return f"FAQ:\n{context}\n\nPertanyaan pelanggan: {question}"


def ask(question, retrieve_fn=None, generate_fn=None):
    """Answer one customer question. The two *_fn arguments exist so tests can fake them."""
    retrieve_fn = retrieve_fn or retrieve
    chunks = retrieve_fn(question)
    best = chunks[0]["distance"] if chunks else 9.9

    if not chunks or best > CUTOFF:
        return {"answer": HANDOFF_MESSAGE, "sources": [], "handoff": True, "best_distance": best}

    if generate_fn is None:
        from src.llm import generate as generate_fn
    answer = generate_fn(SYSTEM, build_user_message(question, chunks))
    if MARKER in answer:
        return {"answer": HANDOFF_MESSAGE, "sources": [], "handoff": True, "best_distance": best}
    sources = [c["source"] for c in chunks[:SOURCES_SHOWN]]
    return {"answer": answer, "sources": sources, "handoff": False, "best_distance": best}
