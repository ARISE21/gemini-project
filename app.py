import hashlib
import os
import unicodedata
from datetime import datetime
import pandas as pd
import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore
from google import genai
from google.genai import types
from PIL import Image

# --- 0. CONFIGURAÇÃO DA PÁGINA & CSS CUSTOMIZADO ---
st.set_page_config(
    page_title="Sentinela Recife | Defesa Civil IA",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    /* Diminui o padding da caixa de upload */
    [data-testid="stFileUploaderDropzone"] {
        padding: 0.2rem 0.5rem !important;
        min-height: auto !important;
    }
    /* Esconde o texto "Drag and drop file here / Limit 200MB" */
    [data-testid="stFileUploaderDropzoneInstructions"] {
        display: none !important;
    }
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    .hero-banner {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 65%, #c2410c 100%);
        padding: 1.4rem 1.8rem;
        border-radius: 14px;
        color: #ffffff;
        margin-bottom: 1.2rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 4px 18px rgba(0, 0, 0, 0.18);
    }
    .hero-title {
        font-size: 1.75rem;
        font-weight: 800;
        margin: 0;
        letter-spacing: -0.5px;
    }
    .hero-subtitle {
        font-size: 0.95rem;
        color: #cbd5e1;
        margin: 0.25rem 0 0 0;
    }
    .live-badge {
        background: rgba(34, 197, 94, 0.18);
        border: 1px solid #22c55e;
        color: #4ade80;
        padding: 0.35rem 0.85rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 700;
        white-space: nowrap;
    }
    div[data-testid="stMetric"] {
        background-color: rgba(30, 41, 59, 0.45);
        border: 1px solid rgba(148, 163, 184, 0.2);
        padding: 0.85rem 1rem;
        border-radius: 12px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.08);
    }
    .incident-card-critical {
        border-left: 5px solid #ef4444;
        background: rgba(239, 68, 68, 0.08);
        padding: 0.9rem 1rem;
        border-radius: 8px;
        margin-bottom: 0.6rem;
    }
    .incident-card-warning {
        border-left: 5px solid #f59e0b;
        background: rgba(245, 158, 11, 0.08);
        padding: 0.9rem 1rem;
        border-radius: 8px;
        margin-bottom: 0.6rem;
    }
</style>
""", unsafe_allow_html=True)

# --- 1. CONFIGURAÇÃO FIREBASE & DADOS INICIAIS ---
if not firebase_admin._apps:
    cred = credentials.Certificate("serviceAccountKey.json")
    firebase_admin.initialize_app(cred)

db = firestore.client()

COORDENADAS_RECIFE = {
    "ibura": (-8.1205, -34.9465),
    "nova_descoberta": (-8.0067, -34.9225),
    "vasco_da_gama": (-8.0150, -34.9189),
    "alto_jose_do_pinho": (-8.0211, -34.9144),
    "dois_unidos": (-7.9975, -34.9103),
    "jordao": (-8.1367, -34.9414),
    "morro_da_conceicao": (-8.0222, -34.9103),
    "passarinho": (-7.9889, -34.9194),
    "afogados": (-8.0786, -34.9094),
    "iputinga": (-8.0372, -34.9383),
    "boa_viagem": (-8.1280, -34.9000),
    "santo_amaro": (-8.0467, -34.8789),
}

DADOS_AREAS_PADRAO = {
    "ibura": {"bairro": "Ibura", "rpa": "RPA 6", "tipo_zona": "Morro", "nivel_alerta": "alerta_maximo", "chuva_24h_mm": 96},
    "nova_descoberta": {"bairro": "Nova Descoberta", "rpa": "RPA 3", "tipo_zona": "Morro", "nivel_alerta": "alerta_maximo", "chuva_24h_mm": 89},
    "vasco_da_gama": {"bairro": "Vasco da Gama", "rpa": "RPA 3", "tipo_zona": "Morro", "nivel_alerta": "atencao", "chuva_24h_mm": 64},
    "alto_jose_do_pinho": {"bairro": "Alto José do Pinho", "rpa": "RPA 3", "tipo_zona": "Morro", "nivel_alerta": "atencao", "chuva_24h_mm": 61},
    "dois_unidos": {"bairro": "Dois Unidos", "rpa": "RPA 2", "tipo_zona": "Morro", "nivel_alerta": "alerta_maximo", "chuva_24h_mm": 85},
    "jordao": {"bairro": "Jordão", "rpa": "RPA 6", "tipo_zona": "Morro", "nivel_alerta": "atencao", "chuva_24h_mm": 58},
    "morro_da_conceicao": {"bairro": "Morro da Conceição", "rpa": "RPA 3", "tipo_zona": "Morro", "nivel_alerta": "atencao", "chuva_24h_mm": 67},
    "passarinho": {"bairro": "Passarinho", "rpa": "RPA 3", "tipo_zona": "Morro", "nivel_alerta": "alerta_maximo", "chuva_24h_mm": 82},
    "afogados": {"bairro": "Afogados", "rpa": "RPA 5", "tipo_zona": "Alagamento", "nivel_alerta": "atencao", "chuva_24h_mm": 52},
    "iputinga": {"bairro": "Iputinga", "rpa": "RPA 4", "tipo_zona": "Alagamento", "nivel_alerta": "normal", "chuva_24h_mm": 28},
    "boa_viagem": {"bairro": "Boa Viagem", "rpa": "RPA 6", "tipo_zona": "Alagamento", "nivel_alerta": "normal", "chuva_24h_mm": 24},
    "santo_amaro": {"bairro": "Santo Amaro", "rpa": "RPA 1", "tipo_zona": "Alagamento", "nivel_alerta": "atencao", "chuva_24h_mm": 49},
}

DADOS_ABRIGOS_PADRAO = {
    "ibura": {"nome": "Escola Municipal Karla Patrícia", "bairros_atendidos": ["ibura", "jordao"], "endereco": "Av. Dois Rios, Ibura", "vagas_disponiveis": 45},
    "nova_descoberta": {"nome": "Escola Municipal Alto da Bondade", "bairros_atendidos": ["nova_descoberta", "vasco_da_gama", "morro_da_conceicao", "alto_jose_do_pinho"], "endereco": "Rua Nova Descoberta, s/n", "vagas_disponiveis": 32},
    "dois_unidos": {"nome": "Escola Municipal Prof. João Francisco", "bairros_atendidos": ["dois_unidos", "passarinho"], "endereco": "Av. Hildebrando de Vasconcelos, Dois Unidos", "vagas_disponiveis": 28},
    "geraldao": {"nome": "Ginásio Geraldão (Apoio Central)", "bairros_atendidos": ["afogados", "iputinga", "boa_viagem", "santo_amaro"], "endereco": "Av. Mascarenhas de Morais, Imbiribeira", "vagas_disponiveis": 120},
}

def normalizar_chave(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )
    return sem_acento.lower().strip().replace(" ", "_")

def inicializar_areas_demo(forcar: bool = False):
    areas_ref = db.collection("areas_risco_v2")
    if forcar or not list(areas_ref.limit(1).stream()):
        for doc_id, info in DADOS_AREAS_PADRAO.items():
            areas_ref.document(doc_id).set(info)

def inicializar_abrigos_demo(forcar: bool = False):
    abrigos_ref = db.collection("abrigos_recife")
    if forcar or not list(abrigos_ref.limit(1).stream()):
        for doc_id, info in DADOS_ABRIGOS_PADRAO.items():
            abrigos_ref.document(doc_id).set(info)

def resetar_demo():
    for doc in db.collection("ocorrencias").stream():
        doc.reference.delete()
    inicializar_areas_demo(forcar=True)
    inicializar_abrigos_demo(forcar=True)
    st.session_state.mensagens = []
    st.session_state.logs_agente = []
    st.session_state.ultimo_audio_hash = None
    st.session_state.ultima_imagem_hash = None

inicializar_areas_demo()
inicializar_abrigos_demo()

# --- SIDEBAR: CONTROLES DE APRESENTAÇÃO ---
with st.sidebar:
    st.header("⚙️ Controles da Demo")
    st.caption("Use este botão entre apresentações para restaurar o Firestore ao estado inicial.")
    if st.button("🔄 Resetar Demo Completa", type="primary", use_container_width=True):
        with st.spinner("A restaurar Firebase Firestore..."):
            resetar_demo()
        st.success("Demo resetada!")
        st.rerun()

def registar_log_tool(nome_tool: str, argumentos: dict, resultado: dict):
    st.session_state.setdefault("logs_agente", []).append({
        "hora": datetime.now().strftime("%H:%M:%S"),
        "ferramenta": nome_tool,
        "argumentos": argumentos,
        "retorno_firebase": resultado,
    })

# --- 2. FERRAMENTAS (FUNCTION CALLING) DO AGENTE ---
def consultar_contexto_bairro(bairro: str) -> dict:
    """Consulta no Firebase o nível de alerta meteorológico do bairro e ocorrências já abertas lá."""
    chave = normalizar_chave(bairro)
    area_doc = db.collection("areas_risco_v2").document(chave).get()
    info_area = area_doc.to_dict() if area_doc.exists else {"bairro": bairro, "nivel_alerta": "desconhecido", "chuva_24h_mm": 30}

    ocorrencias_docs = db.collection("ocorrencias").where("bairro_chave", "==", chave).where("status", "==", "aberta").stream()
    ocorrencias_ativas = [{"id": d.id, **d.to_dict()} for d in ocorrencias_docs]

    resultado = {
        "dados_meteorologicos_area": info_area,
        "ocorrencias_ja_abertas": ocorrencias_ativas
    }
    registar_log_tool("consultar_contexto_bairro", {"bairro": bairro}, resultado)
    return resultado

def acionar_vistoria_emergencia(
    bairro: str,
    endereco_referencia: str,
    tipo_risco: str,
    gravidade: str,
    requer_evacuacao: bool,
    resumo_tecnico: str
) -> dict:
    """Regista uma nova ocorrência oficial de risco no Firebase Firestore para acionar a equipa da Defesa Civil."""
    chave = normalizar_chave(bairro)
    doc_ref = db.collection("ocorrencias").document()
    payload = {
        "bairro": bairro,
        "bairro_chave": chave,
        "endereco": endereco_referencia,
        "tipo_risco": tipo_risco,
        "gravidade": gravidade.lower(),
        "requer_evacuacao": requer_evacuacao,
        "resumo": resumo_tecnico,
        "status": "aberta",
        "relatos_confirmados": 1,
        "criado_em": datetime.now().strftime("%H:%M:%S")
    }
    doc_ref.set(payload)

    if gravidade.lower() in ["alta", "critica"]:
        db.collection("areas_risco_v2").document(chave).set({
            "bairro": bairro,
            "nivel_alerta": "alerta_maximo"
        }, merge=True)

    resultado = {"protocolo": doc_ref.id[:8].upper(), "status": "registrado_no_firebase"}
    registar_log_tool(
        "acionar_vistoria_emergencia",
        {
            "bairro": bairro,
            "endereco": endereco_referencia,
            "tipo_risco": tipo_risco,
            "gravidade": gravidade,
            "requer_evacuacao": requer_evacuacao,
        },
        resultado,
    )
    return {"protocolo": doc_ref.id[:8].upper(), "status": "registrado_no_firebase", "dados": payload}

def reforcar_ocorrencia_existente(ocorrencia_id: str, detalhe_adicional: str) -> dict:
    """Incrementa o contador de relatos de uma ocorrência já aberta no mesmo local, evitando duplicados."""
    doc_ref = db.collection("ocorrencias").document(ocorrencia_id)
    doc = doc_ref.get()
    if doc.exists:
        atual = doc.to_dict()
        novo_total = atual.get("relatos_confirmados", 1) + 1
        doc_ref.update({
            "relatos_confirmados": novo_total,
            "resumo": f"{atual.get('resumo')} | Reforço: {detalhe_adicional}"
        })
        resultado = {"sucesso": True, "novo_total_relatos": novo_total}
    else:
        resultado = {"sucesso": False, "erro": "Ocorrência não encontrada"}

    registar_log_tool(
        "reforcar_ocorrencia_existente",
        {"ocorrencia_id": ocorrencia_id, "detalhe_adicional": detalhe_adicional},
        resultado,
    )
    return resultado

def indicar_e_reservar_abrigo(bairro: str, quantidade_pessoas: int = 1) -> dict:
    """Consulta o abrigo seguro da Prefeitura do Recife mais próximo do bairro, reserva vagas no Firebase e retorna o endereço."""
    chave = normalizar_chave(bairro)
    abrigos = list(db.collection("abrigos_recife").stream())

    abrigo_escolhido = None
    for doc in abrigos:
        d = doc.to_dict()
        if chave in d.get("bairros_atendidos", []) and d.get("vagas_disponiveis", 0) >= quantidade_pessoas:
            abrigo_escolhido = (doc.id, d)
            break

    if not abrigo_escolhido:
        doc_central = db.collection("abrigos_recife").document("geraldao").get()
        if doc_central.exists:
            abrigo_escolhido = (doc_central.id, doc_central.to_dict())

    if abrigo_escolhido:
        doc_id, dados = abrigo_escolhido
        novas_vagas = max(0, dados.get("vagas_disponiveis", 0) - quantidade_pessoas)
        db.collection("abrigos_recife").document(doc_id).update({"vagas_disponiveis": novas_vagas})
        resultado = {
            "abrigo": dados["nome"],
            "endereco": dados["endereco"],
            "vagas_reservadas": quantidade_pessoas,
            "vagas_restantes_no_local": novas_vagas,
        }
    else:
        resultado = {"erro": "Nenhum abrigo com vagas disponíveis encontrado."}

    registar_log_tool(
        "indicar_e_reservar_abrigo",
        {"bairro": bairro, "quantidade_pessoas": quantidade_pessoas},
        resultado,
    )
    return resultado

# --- 3. CARREGAR DADOS PARA KPIS & PAINEL ---
areas_docs = list(db.collection("areas_risco_v2").stream())
ocorrencias_docs = list(db.collection("ocorrencias").stream())
abrigos_docs = list(db.collection("abrigos_recife").stream())

abertas = [oc for oc in ocorrencias_docs if oc.to_dict().get("status", "aberta") == "aberta"]
resolvidas = [oc for oc in ocorrencias_docs if oc.to_dict().get("status") == "resolvida"]
qtd_alerta_max = sum(1 for a in areas_docs if a.to_dict().get("nivel_alerta") == "alerta_maximo")
total_vagas = sum(ab.to_dict().get("vagas_disponiveis", 0) for ab in abrigos_docs)
total_acoes_agente = len(st.session_state.get("logs_agente", []))

# --- 4. CABEÇALHO & BARRA DE KPIS ---
st.markdown("""
<div class="hero-banner">
    <div>
        <p class="hero-title">🛡️ Sentinela Recife — Defesa Civil IA</p>
        <p class="hero-subtitle">Agente Autónomo Multimodal (Texto, Foto e Voz) com Despacho e Abrigos em Tempo Real</p>
    </div>
    <div class="live-badge">● OPERAÇÃO AO VIVO • RPAs 1–6</div>
</div>
""", unsafe_allow_html=True)

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("🔴 Áreas em Alerta Máximo", f"{qtd_alerta_max} / {len(areas_docs)}", "Monitoramento Pluviométrico", delta_color="off")
kpi2.metric("🚨 Ocorrências Abertas", str(len(abertas)), f"{len(resolvidas)} resolvidas", delta_color="off")
kpi3.metric("🏠 Vagas em Abrigos", str(total_vagas), f"{len(abrigos_docs)} pontos ativos", delta_color="off")
kpi4.metric("🧠 Ações do Agente (Tools)", str(total_acoes_agente), "Function Calling em tempo real", delta_color="off")

st.markdown("")

# --- 5. LAYOUT PRINCIPAL (CHAT + PAINEL OPERACIONAL) ---
col_chat, col_painel = st.columns([1.05, 1.15], gap="large")

with col_chat:
    st.subheader("💬 Canal do Cidadão")

    # Cenários rápidos para a demo
    st.caption("⚡ Simulação rápida (1 clique):")
    c1, c2, c3 = st.columns(3)
    prompt_rapido = None
    if c1.button("🟢 Poça Boa Viagem", use_container_width=True):
        prompt_rapido = "Estou na Av. Boa Viagem, choveu um pouco e formou uma poça pequena na calçada, mas o trânsito segue normal."
    if c2.button("🔴 Muro no Ibura", use_container_width=True):
        prompt_rapido = "Socorro! Moro na ladeira do Ibura com minha família de 4 pessoas, o muro de arrimo rachou e está descendo lama no quintal!"
    if c3.button("🔁 2.º Relato Ibura", use_container_width=True):
        prompt_rapido = "Sou vizinho aqui na ladeira do Ibura, confirmo que o muro rachou ainda mais e começou a cair pedra na escadaria!"

    col_foto, col_voz = st.columns(2)
    with col_foto:
        imagem_upload = st.file_uploader("📷 Foto do local (opcional)", type=["jpg", "jpeg", "png"])
    with col_voz:
        audio_gravado = st.audio_input("🎙️ Gravar relato por voz")

    if "mensagens" not in st.session_state:
        st.session_state.mensagens = []
    if "ultimo_audio_hash" not in st.session_state:
        st.session_state.ultimo_audio_hash = None
    if "ultima_imagem_hash" not in st.session_state:
        st.session_state.ultima_imagem_hash = None

    # Caixa de chat com scroll fixo
    chat_box = st.container(height=340, border=True)
    with chat_box:
        if not st.session_state.mensagens:
            st.info("Envie texto, grave um áudio ou clique num cenário acima para iniciar a triagem autônoma.")
        for msg in st.session_state.mensagens:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    prompt_digitado = st.chat_input("Descreva a ocorrência (bairro, endereço, situação)...")

    # Verifica se há um áudio novo gravado
    audio_bytes = None
    audio_mime = "audio/wav"

    if audio_gravado is not None:
        raw_bytes = audio_gravado.getvalue()
        audio_hash = hashlib.md5(raw_bytes).hexdigest()
        if audio_hash != st.session_state.ultimo_audio_hash:
            audio_bytes = raw_bytes
            audio_mime = audio_gravado.type or "audio/wav"
            st.session_state.ultimo_audio_hash = audio_hash

    # Verifica se há uma imagem nova para não reenviar a mesma foto
    imagem_nova = None
    if imagem_upload is not None:
        img_hash = hashlib.md5(imagem_upload.getvalue()).hexdigest()
        if img_hash != st.session_state.ultima_imagem_hash:
            imagem_nova = imagem_upload
            st.session_state.ultima_imagem_hash = img_hash

    prompt_usuario = prompt_rapido or prompt_digitado

    if prompt_usuario or audio_bytes:
        texto_exibicao = prompt_usuario if prompt_usuario else "🎙️ *[Relato de voz enviado pelo cidadão]*"
        st.session_state.mensagens.append({"role": "user", "content": texto_exibicao})

        with chat_box:
            with st.chat_message("user"):
                st.markdown(texto_exibicao)
                if imagem_nova:
                    st.image(imagem_nova, width=120)

        client = genai.Client()
        config = types.GenerateContentConfig(
            system_instruction=(
                "És o Agente Operacional de Triagem da Defesa Civil do Recife. "
                "Tua missão é avaliar relatos de risco urbano (por texto, foto ou áudio) e tomar decisões reais no sistema.\n"
                "FLUXO OBRIGATÓRIO:\n"
                "1. Identifica o bairro e o risco no relato (ouve atentamente o áudio e/ou analisa a imagem se enviados).\n"
                "2. Chama SEMPRE `consultar_contexto_bairro` primeiro para ver o nível de chuva/alerta do bairro e se já há chamado aberto.\n"
                "3. DECISÃO:\n"
                "   - Se já houver ocorrência idêntica aberta no mesmo local, chama `reforcar_ocorrencia_existente` em vez de duplicar.\n"
                "   - Se for um risco real novo (especialmente em áreas de morro ou com alerta_maximo/chuva alta), chama `acionar_vistoria_emergencia` definindo `requer_evacuacao=True` caso haja risco de deslizamento ou desabamento.\n"
                "   - Se `requer_evacuacao=True` ou o morador pedir abrigo, chama TAMBÉM `indicar_e_reservar_abrigo` para reservar vagas (usando o número de pessoas citado ou 1 por padrão) e informar o endereço exato do abrigo mais próximo.\n"
                "   - Se for apenas chuva leve sem risco estrutural ou bloqueio, orienta o cidadão sem abrir emergência crítica.\n"
                "4. Responde de forma clara, calma, direta e informa o protocolo gerado, endereço do abrigo (se reservado) e medidas imediatas de segurança."
            ),
            tools=[
                consultar_contexto_bairro,
                acionar_vistoria_emergencia,
                reforcar_ocorrencia_existente,
                indicar_e_reservar_abrigo,
            ],
            temperature=0.1,
        )

        conteudos = []
        if prompt_usuario:
            conteudos.append(prompt_usuario)
        if audio_bytes:
            conteudos.append("Ouve este relato de áudio de um cidadão do Recife e executa o protocolo de triagem da Defesa Civil:")
            conteudos.append(types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime))
        if imagem_nova:
            conteudos.append(Image.open(imagem_nova))

        try:
            with st.spinner("🤖 Agente a processar relato e executar ferramentas no Firebase..."):
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=conteudos,
                    config=config,
                )
            st.session_state.mensagens.append({"role": "assistant", "content": response.text})
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao processar o relato com o Gemini: {e}")

    # Raio-X do Agente
    with st.expander("🧠 Raio-X do Agente (Auditoria de Function Calling)", expanded=True):
        logs = st.session_state.get("logs_agente", [])
        if not logs:
            st.caption("As chamadas de ferramentas ao Firebase aparecerão aqui em tempo real.")
        else:
            if st.button("🗑️ Limpar logs da sessão"):
                st.session_state.logs_agente = []
                st.rerun()
            for log in reversed(logs):
                st.markdown(f"**`[{log['hora']}]` 🛠️ `{log['ferramenta']}`**")
                st.json({
                    "input_gemini": log["argumentos"],
                    "output_firebase": log["retorno_firebase"],
                })

with col_painel:
    col_tit, col_btn = st.columns([3, 1])
    col_tit.subheader("📡 Painel Operacional (Firestore)")
    if col_btn.button("🔄 Atualizar", use_container_width=True):
        st.rerun()

    tab_oc, tab_mapa, tab_areas, tab_abrigos = st.tabs([
        f"🚨 Ocorrências ({len(abertas)})",
        "🗺️ Mapa Recife",
        f"🌧️ Áreas ({len(areas_docs)})",
        f"🏠 Abrigos ({total_vagas})"
    ])

    with tab_oc:
        if not abertas:
            st.success("✅ Nenhuma ocorrência crítica aberta no momento.")
        else:
            for oc in abertas:
                dados = oc.to_dict()
                is_crit = dados.get("requer_evacuacao") or dados.get("gravidade") == "critica"
                classe_css = "incident-card-critical" if is_crit else "incident-card-warning"
                badge = "🚨 EVACUAÇÃO IMEDIATA" if dados.get("requer_evacuacao") else f"⚠️ GRAVIDADE: {dados.get('gravidade', '').upper()}"

                st.markdown(f"""
                <div class="{classe_css}">
                    <strong>[{dados.get('bairro')}] {dados.get('tipo_risco', '').upper()}</strong> &nbsp;•&nbsp; <span>{badge}</span><br>
                    <small>📍 {dados.get('endereco')} &nbsp;|&nbsp; 👥 {dados.get('relatos_confirmados', 1)} relato(s) &nbsp;|&nbsp; 🕒 {dados.get('criado_em')}</small>
                    <p style="margin: 0.45rem 0 0 0; font-size: 0.92rem;">{dados.get('resumo')}</p>
                </div>
                """, unsafe_allow_html=True)

                if st.button("✅ Marcar como Atendida", key=f"resolver_{oc.id}"):
                    db.collection("ocorrencias").document(oc.id).update({
                        "status": "resolvida",
                        "resolvida_em": datetime.now().strftime("%H:%M:%S")
                    })
                    st.rerun()

        if resolvidas:
            with st.expander(f"✔️ Histórico de Resolvidas ({len(resolvidas)})", expanded=False):
                for oc in resolvidas:
                    dados = oc.to_dict()
                    st.caption(f"✔️ **[{dados.get('bairro')}]** {dados.get('tipo_risco', '').upper()} — {dados.get('endereco')} (Encerrada às {dados.get('resolvida_em', '-')})")

    with tab_mapa:
        st.caption("🔴 Alerta Máximo  |  🟡 Atenção  |  🟢 Normal  (Pontos maiores indicam ocorrências ativas no bairro)")
        bairros_com_ocorrencia = {oc.to_dict().get("bairro_chave") for oc in abertas}
        pontos_mapa = []

        for a in areas_docs:
            chave = a.id
            d = a.to_dict()
            if chave in COORDENADAS_RECIFE:
                lat, lon = COORDENADAS_RECIFE[chave]
                nivel = d.get("nivel_alerta", "normal")
                cor_hex = "#ef4444" if nivel == "alerta_maximo" else ("#f59e0b" if nivel == "atencao" else "#22c55e")
                tamanho = 350 if chave in bairros_com_ocorrencia else 160
                pontos_mapa.append({
                    "lat": lat,
                    "lon": lon,
                    "cor": cor_hex,
                    "tamanho": tamanho,
                })

        if pontos_mapa:
            df_mapa = pd.DataFrame(pontos_mapa)
            st.map(df_mapa, latitude="lat", longitude="lon", color="cor", size="tamanho", zoom=11)

    with tab_areas:
        st.caption("Monitoramento em tempo real por Região Político-Administrativa (RPAs 1 a 6)")
        for i in range(0, len(areas_docs), 3):
            cols_areas = st.columns(3)
            for j, a in enumerate(areas_docs[i:i+3]):
                d = a.to_dict()
                cor = "🔴" if d.get("nivel_alerta") == "alerta_maximo" else ("🟡" if d.get("nivel_alerta") == "atencao" else "🟢")
                cols_areas[j].metric(
                    label=f"{cor} {d.get('bairro')}",
                    value=f"{d.get('chuva_24h_mm', 0)} mm",
                    delta=f"{d.get('rpa', '')} • {d.get('tipo_zona', '')}",
                    delta_color="off"
                )

    with tab_abrigos:
        st.caption("Capacidade e reserva automática controlada pelo agente via Firestore")
        cols_abr = st.columns(2)
        for idx, ab in enumerate(abrigos_docs):
            d = ab.to_dict()
            cols_abr[idx % 2].metric(
                label=f"🏠 {d.get('nome')}",
                value=f"{d.get('vagas_disponiveis')} vagas",
                delta=d.get("endereco"),
                delta_color="off"
            )