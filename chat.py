"""
CHAT SCREEN WITH THE ASSISTANT
"""

import streamlit as st

from lib import fill, break_closing_tag, load
from costs import cost
from providers import ask, MINI_MODEL


def main() -> None:
    st.set_page_config(page_title="Los Angeles Lakers SK Destek", page_icon="⚽")
    st.title("Los Angeles Lakers SK Taraftar Destek")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    with st.sidebar:
        provider = st.segmented_control(
            "Sağlayıcı", list(MINI_MODEL), default="claude", required=True
        )

        model = st.text_input("Model", MINI_MODEL[provider], disabled=True)
        temperature = st.slider("Temperature", 0.0, 2.0, 0.7, 0.1)
        max_token = st.number_input("Max token", 64, 4000, 800, 64)
        version = st.segmented_control("Versiyon", [1, 2], default=1, required=True)

        st.button(
            "Sohbeti temizle",
            on_click=lambda: st.session_state.update(messages=[]),
        )

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m.get("display", m["content"]))

    if prompt := st.chat_input("Sorunuzu yazın...", submit_mode="disable"):
        system = load("assistant_system", version)
        user = fill(
            load("assistant_user", version),
            message=break_closing_tag(prompt, "message"),
        )

        user_msg = {"role": "user", "content": user, "display": prompt}

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            box = st.empty()
            box.markdown(":shimmer[Yazıyor...]")

            try:
                s = ask(
                    provider,
                    model,
                    system,
                    [
                        {"role": m["role"], "content": m["content"]}
                        for m in st.session_state.messages + [user_msg]
                    ],
                    max_token,
                    temperature,
                )

                text = box.write_stream(s)
                a = s.answer

                if a is None:
                    raise RuntimeError("Stream ended without a final answer")

                if not text:
                    raise RuntimeError("Model boş cevap döndü")

                actual, without_cache = cost(model, a)
            except Exception as e:
                box.error(f"Hata: {e}")
            else:
                st.caption(
                    f"{a.prompt_tokens} in / {a.completion_tokens} out · "
                    f"ilk token {a.ttft or 0:.2f}s · toplam {a.seconds:.2f}s"
                )

                st.session_state.messages += [
                    user_msg,
                    {
                        "role": "assistant",
                        "content": text,
                        "usage": {
                            "input": a.prompt_tokens,
                            "cached": a.cached_tokens,
                            "output": a.completion_tokens,
                            "cost": actual,
                            "no_cache_cost": without_cache,
                        },
                    },
                ]

    used = [m["usage"] for m in st.session_state.messages if "usage" in m]

    if used:
        total = {k: sum(u[k] for u in used) for k in used[0]}
        saved = total["no_cache_cost"] - total["cost"]
        hit = 100 * total["cached"] / total["input"] if total["input"] else 0
        saved_pct = (
            100 * saved / total["no_cache_cost"] if total["no_cache_cost"] else 0
        )

        st.divider()
        st.subheader(f"Sohbet özeti · {len(used)} cevap")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Toplam token", f"{total['input'] + total['output']:,}")
        c2.metric(
            "Cache'ten okunan",
            f"{total['cached']:,}",
            f"input'un %{hit:.0f}'i",
            delta_color="off",
        )

        c3.metric("Harcanan", f"${total['cost']:.6f}")
        c4.metric("Cache tasarrufu", f"${saved:.6f}", f"%{saved_pct:.0f}")

        st.caption(
            f"Input {total['input']:,} · Output {total['output']:,} · "
            f"Cache olmasaydı ${total['no_cache_cost']:.6f} harcanacaktı."
        )


if __name__ == "__main__":
    main()
