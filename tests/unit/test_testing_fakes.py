from rag_course.testing import DeterministicChat, DeterministicEmbeddings


def test_embeddings_fake_son_deterministas() -> None:
    fake = DeterministicEmbeddings(dimensions=8)
    assert fake.embed_query("same") == fake.embed_query("same")
    assert len(fake.embed_query("same")) == 8


def test_chat_fake_cuenta_llamadas() -> None:
    fake = DeterministicChat(("uno", "dos"))
    assert fake.invoke("x").content == "uno"
    assert fake.invoke("x").content == "dos"
    assert fake.call_count == 2
