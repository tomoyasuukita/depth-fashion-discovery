import streamlit as st

st.set_page_config(page_title="DEPTH — Privacy Policy", page_icon="↘")
st.title("PRIVACY POLICY")
st.caption("Draft for demand validation — to be finalised by the operator before monetisation.")
st.write(
    "DEPTH does not require an account and does not ask for your name, "
    "email address or payment details."
)
st.markdown("**What is measured**")
st.write(
    "Anonymous usage events (session start, recommendation views, "
    "explore / save / find-it clicks), a random session identifier, "
    "and the referral source/campaign parameters in the URL. Events "
    "are stored in Supabase and used only to improve recommendations "
    "and measure demand."
)
st.markdown("**What is not collected**")
st.write("No account credentials, no payment information, no precise location.")
st.markdown("**Saved items**")
st.write(
    "Items you save are kept in your browser session only and are "
    "not linked to your identity."
)
