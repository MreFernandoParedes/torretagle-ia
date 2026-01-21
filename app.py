import streamlit as st
import pandas as pd
from database import init_dbs, get_auth_session, get_learning_session, get_support_session, User, VerificationCode, LearningComment, SupportComment, QuizResult
import streamlit.components.v1 as components
import extra_streamlit_components as stx
import time

# --- CONFIGURACIÓN INICIAL ---
st.set_page_config(
    page_title="Portal IA | MRE",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inicializar DBs
if 'db_initialized' not in st.session_state:
    init_dbs()
    st.session_state['db_initialized'] = True

# --- ESTÉTICA INSTITUCIONAL (CSS) ---
# Colores MRE: Rojo (#B91D2C), Blanco (#FFFFFF), Gris Oscuro (#333333)
mre_style = """
<style>
    /* Variables Globales */
    :root {
        --mre-red: #E30613;
        --mre-gray: #333333;
        --mre-light-gray: #f0f2f6;
    }
    
    /* Fix Vibración (Scrollbar Jitter) */
    html, body {
        overflow-y: scroll; /* Fuerza barra de desplazamiento vertical siempre */
        height: 100%;
    }
    
    /* Headers */
    h1, h2, h3 {
        color: var(--mre-gray);
        font-family: 'Arial', sans-serif;
    }
    h1 {
        border-bottom: 2px solid var(--mre-red);
        padding-bottom: 10px;
    }
    
    /* Botones Estándar (Secundarios) - Fondo Blanco, Texto Rojo */
    /* Botones Estándar (Inspirado en Imagen Referencia) - Fondo Rojo Sólido, Texto Blanco */
    /* --- ESTILOS DE BOTONES --- */
    
    /* 1. Botones PRIMARIOS (Ingresar, Crear Cuenta, etc.) - ROJO */
    button[kind="primary"], button[data-testid="baseButton-primary"] {
        background-color: var(--mre-red) !important;
        color: white !important;
        border: 1px solid var(--mre-red) !important;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        transition: all 0.3s ease;
    }
    button[kind="primary"]:hover, button[data-testid="baseButton-primary"]:hover {
        background-color: #B3000F !important;
        color: white !important;
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
    }
    
    /* 2. Botones SECUNDARIOS (Registrarse, Olvidaste, Tools, etc.) - DEFAULT */
    /* Dejamos que Streamlit maneje el estilo default (gris/blanco) para que coincidan */
    /* Solo aplicamos hover rojo para consistencia de marca simple */
    
    button[kind="secondary"]:hover, 
    button[data-testid="baseButton-secondary"]:hover,
    div[data-testid="stFormSubmitButton"] button[kind="secondary"]:hover,
    .stButton>button:hover {
        border-color: var(--mre-red) !important;
        color: var(--mre-red) !important;
        background-color: #fff !important;
    }
    
    /* Estilo base para botones secundarios (Abrir Aplicación) para darles borde gris */
    .stButton > button {
        border: 1px solid #ccc !important;
        border-radius: 5px !important;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: var(--mre-light-gray);
        border-right: 1px solid #ddd;
    }
    
    /* ELIMINAR DECORACIÓN DE STREAMLIT */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* 1. Ocultar Toolbar completo (Deploy, Menu, etc.) */
    [data-testid="stToolbar"] {
        visibility: hidden !important;
        display: none !important;
    }
    
    /* 2. Ocultar específicamente botones de deploy (redirección) */
    .stDeployButton {
        display: none !important;
        visibility: hidden !important;
    }
    
    /* 3. Hacer Header Transparente */
    header[data-testid="stHeader"] {
        background: transparent !important;
    }
    
    /* 4. IMPORTANTE: Forzar visibilidad del BOTÓN DEL MENÚ (Izquierda) */
    [data-testid="collapsedControl"] {
        visibility: visible !important;
        display: block !important;
        z-index: 1000000 !important;
        color: var(--mre-red) !important;
    }
    
    /* 5. Ajustar espaciado superior */
    .block-container {
        padding-top: 2rem !important;
    }

    /* 6. Ocultar enlaces de anclaje (cadenas) en encabezados */
    .stMarkdown h1 a, .stMarkdown h2 a, .stMarkdown h3 a, .stMarkdown h4 a {
        display: none !important;
        pointer-events: none;
    }
    a.anchor-link {
        display: none !important;
    }
</style>
"""
st.markdown(mre_style, unsafe_allow_html=True)

# --- GESTIóN DE COOKIES Y SESIÓN ---
# Inicializar Cookie Manager (Debe ser singleton en lo posible para evitar recargas multiples)
# Inicializar Cookie Manager
cookie_manager = stx.CookieManager()

# Intentar recuperar sesión de cookie si no estamos logueados
if 'logged_in' not in st.session_state or not st.session_state.logged_in:
    # Pequeña espera para asegurar carga de cookies
    # time.sleep(0.1) 
    print("Checking cookies...")
    cookies = cookie_manager.get_all()
    user_cookie = cookies.get("active_user")
    
    if user_cookie:
        session = get_auth_session()
        # Verificar que el usuario de la cookie sea válido
        user_db = session.query(User).filter_by(username=user_cookie).first()
        if user_db:
            st.session_state.logged_in = True
            st.session_state.user = user_db.username
            st.session_state.role = user_db.role
            # No hacemos rerun aquí para evitar loops infinitos si la cookie ya estaba, 
            # pero si acabamos de cargar, el flujo continuará abajo.
        session.close()

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'user' not in st.session_state:
    st.session_state.user = None

# --- FUNCIONES DE INTERFAZ ---
import random
import string
import base64
import datetime
import smtplib

from email.message import EmailMessage

def get_img_as_base64(file):
    try:
        with open(file, "rb") as f:
            data = f.read()
        return base64.b64encode(data).decode()
    except:
        return "" 

def send_email_code(email_dest, code):
    """Envía el código de verificación por correo usando SMTP configurado en secrets.toml"""
    try:
        # Verificar si hay configuración de secretos
        if "email" not in st.secrets:
            return True 

        secrets = st.secrets["email"]
        msg = EmailMessage()
        msg['Subject'] = 'Código de Verificación - Portal Super-IA'
        msg['From'] = secrets["sender_email"]
        msg['To'] = email_dest

        # Contenido HTML Profesional
        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <div style="max-width: 500px; margin: 0 auto; padding: 20px; border: 1px solid #eee; border-radius: 10px;">
                    <h2 style="color: #B91D2C; text-align: center;">Portal Super-IA</h2>
                    <p>Hola,</p>
                    <p>Para completar tu registro, utiliza el siguiente código de verificación:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; text-align: center; border-radius: 5px; margin: 20px 0;">
                        <span style="font-size: 24px; font-weight: bold; letter-spacing: 5px; color: #B91D2C;">{code}</span>
                    </div>
                    <p style="font-size: 12px; color: #666; text-align: center;">Este código expirará en 10 minutos.<br>Si no solicitaste este código, ignora este mensaje.</p>
                </div>
            </body>
        </html>
        """
        msg.set_content(f"Tu código es: {code}") # Texto plano fallback
        msg.add_alternative(html_content, subtype='html')

        # Conexión SMTP
        if secrets["smtp_port"] == 465:
            server = smtplib.SMTP_SSL(secrets["smtp_server"], secrets["smtp_port"])
        else:
            server = smtplib.SMTP(secrets["smtp_server"], secrets["smtp_port"])
            server.starttls()
            
        server.login(secrets["sender_email"], secrets["password"])
        server.send_message(msg)
        server.quit()
        return "OK"
    except Exception as e:
        return f"Error: {str(e)}"

def generate_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

def login_page():
     # Modos: 'login', 'register', 'forgot_password'
     if 'auth_mode' not in st.session_state:
        st.session_state.auth_mode = 'login'

     # Background Login
     bg_img = get_img_as_base64("assets/fondo.png")
     st.markdown(f"""
     <style>
     .stApp {{
         background-image: url("data:image/png;base64,{bg_img}");
         background-size: cover;
         background-position: center;
         background-repeat: no-repeat;
         background-attachment: fixed;
     }}
     /* Contenedor blanco semitransparente para el login para mejorar legibilidad */
     [data-testid="stForm"] {{
         background-color: rgba(255, 255, 255, 0.9);
         padding: 20px;
         border-radius: 10px;
         box-shadow: 0 4px 6px rgba(0,0,0,0.1);
     }}
     </style>
     """, unsafe_allow_html=True)

     col1, col2, col3 = st.columns([1, 2, 1])
     with col2:
        # Centrado perfecto usando Flexbox y HTML puro
        img_b64 = get_img_as_base64("assets/logo_mre.png")
        st.markdown(f"""
            <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; margin-bottom: 2rem;">
                <img src="data:image/png;base64,{img_b64}" style="width: 60%; max-width: 350px; height: auto;">
                <h3 style="text-align: center; margin-top: 1rem; color: #333;">Portal de IA del MRE</h3>
            </div>
        """, unsafe_allow_html=True)
        
        # --- LOGIN ---
        if st.session_state.auth_mode == 'login':
            with st.form("login_form"):
                st.subheader("Acceso Institucional")
                username = st.text_input("Usuario (Email)", placeholder="usuario@rree.gob.pe")
                password = st.text_input("Contraseña", type="password")
                
                # Layout de botones lado a lado
                c_login, c_reg = st.columns(2)
                
                with c_login:
                     # El primer botón submit suele ser el default para "Enter"
                     submit_login = st.form_submit_button("Ingresar", type="primary", use_container_width=True)
                with c_reg:
                     # Usamos submit_button también para mantenerlos dentro del form alineados
                     submit_register = st.form_submit_button("Registrarse", use_container_width=True)
            
            # Lógica fuera del layout visual, basada en los returns de los botones
            if submit_login:
                session = get_auth_session()
                user = session.query(User).filter((User.username == username) | (User.email == username)).filter_by(password=password).first()
                if user:
                    st.session_state.logged_in = True
                    st.session_state.user = user.username
                    st.session_state.role = user.role
                    
                    # Guardar Cookie (Expira en 30 días)
                    cookie_manager.set("active_user", user.username, expires_at=datetime.datetime.now() + datetime.timedelta(days=30))
                    
                    st.success("Acceso concedido")
                    st.rerun()
                else:
                    st.error("Credenciales inválidas")
                session.close()

            if submit_register:
                st.session_state.auth_mode = 'register'
                st.rerun()
            
            # Botón fuera del form, estilo consistente
            if st.button("¿Olvidaste tu contraseña?", use_container_width=True):
                st.session_state.auth_mode = 'forgot_password'
                st.rerun()

        # --- REGISTRO ---
        elif st.session_state.auth_mode == 'register':
            st.subheader("Nuevo Usuario")
            
            if 'reg_step' not in st.session_state:
                st.session_state.reg_step = 1

            if st.session_state.reg_step == 1:
                with st.form("register_step1"):
                    email_reg = st.text_input("Correo Institucional (@rree.gob.pe)")
                    password_reg = st.text_input("Crear Contraseña", type="password")
                    
                    submit_reg = st.form_submit_button("Continuar")
                    
                    if submit_reg:
                        if not email_reg.endswith("@rree.gob.pe"):
                            st.error("El correo debe ser del dominio @rree.gob.pe")
                        else:
                            session = get_auth_session()
                            if session.query(User).filter_by(email=email_reg).first():
                                st.error("El correo ya está registrado")
                            else:
                                # Generar código local
                                code = generate_code()
                                # Guardar código pendiente
                                pending = session.query(VerificationCode).filter_by(email=email_reg).first()
                                if not pending:
                                    pending = VerificationCode(email=email_reg, code=code, password_hash=password_reg)
                                    session.add(pending)
                                else:
                                    pending.code = code
                                    pending.password_hash = password_reg
                                session.commit()
                                
                                # Intentar enviar correo real (Outlook)
                                result = send_email_code(email_reg, code)
                                
                                st.session_state.reg_email = email_reg
                                st.session_state.reg_step = 2

                                if result == "OK":
                                    st.success(f"✅ Código enviado a {email_reg}. Revisa tu bandeja de Entrada o SPAM.")
                                else:
                                    # Fallback CLAVE DE EMERGENCIA
                                    st.warning(f"⚠️ **CÓDIGO TEMPORAL**: El envío de correos está bloqueado por la red. \n\n Usa este código para completar tu registro: **{code}**")
                                
                                st.rerun()
                            session.close()

            elif st.session_state.reg_step == 2:
                # Recuperar para mostrar en pantalla si se pierde
                session = get_auth_session()
                pending = session.query(VerificationCode).filter_by(email=st.session_state.reg_email).first()
                if pending:
                    st.success(f"✉️ (Simulación) Hemos enviado un código a {st.session_state.reg_email}. \n\n **Tu código es: {pending.code}**")
                
                with st.form("register_step2"):
                    code_input = st.text_input("Ingresar Código de Verificación")
                    submit_verify = st.form_submit_button("Crear Cuenta", type="primary")
                    
                    if submit_verify:
                        if pending and pending.code == code_input:
                            new_user = User(
                                username=st.session_state.reg_email.split('@')[0], 
                                email=st.session_state.reg_email,
                                password=pending.password_hash
                            )
                            session.add(new_user)
                            session.delete(pending)
                            session.commit()
                            st.success("¡Cuenta creada! Inicia sesión.")
                            st.session_state.reg_step = 1
                            st.session_state.auth_mode = 'login'
                            st.rerun()
                        else:
                            st.error("Código incorrecto")
                session.close()
            
            if st.button("Cancelar"):
                st.session_state.reg_step = 1
                st.session_state.auth_mode = 'login'
                st.rerun()

        # --- RECUPERAR CONTRASEÑA ---
        elif st.session_state.auth_mode == 'forgot_password':
            st.subheader("Recuperar Contraseña")
            
            if 'forgot_step' not in st.session_state:
                st.session_state.forgot_step = 1
                
            if st.session_state.forgot_step == 1:
                with st.form("forgot_step1"):
                    email_forgot = st.text_input("Ingresa tu correo registrado")
                    submit_forgot = st.form_submit_button("Enviar Código de Recuperación")
                    
                    if submit_forgot:
                        session = get_auth_session()
                        user = session.query(User).filter_by(email=email_forgot).first()
                        if not user:
                            st.error("Correo no encontrado.")
                        else:
                             code = generate_code()
                             # Reusar tabla VerificationCode
                             # Si existe registro previo, actualizar
                             pending = session.query(VerificationCode).filter_by(email=email_forgot).first()
                             if not pending:
                                 pending = VerificationCode(email=email_forgot, code=code, password_hash="RESET_MODE")
                                 session.add(pending)
                             else:
                                 pending.code = code
                                 pending.password_hash = "RESET_MODE"
                             session.commit()
                             
                             # Intentar enviar correo real
                             result = send_email_code(email_forgot, code)
                             
                             st.session_state.forgot_email = email_forgot
                             st.session_state.forgot_step = 2

                             if result == "OK":
                                 st.success(f"✅ Código de recuperación enviado a {email_forgot}.")
                             else:
                                 st.warning(f"⚠️ Error de envío (Red/SMTP). \n\n **Tu código de recuperación es: {code}**")
                             
                             st.rerun()
                        session.close()

            elif st.session_state.forgot_step == 2:
                # Recuperar para mostrar
                session = get_auth_session()
                pending = session.query(VerificationCode).filter_by(email=st.session_state.forgot_email).first()
                if pending:
                     st.info(f"Código para {st.session_state.forgot_email}: **{pending.code}**")

                with st.form("forgot_step2"):
                    code_in = st.text_input("Código de Verificación")
                    new_pass = st.text_input("Nueva Contraseña", type="password")
                    submit_reset = st.form_submit_button("Cambiar Contraseña", type="primary")
                    
                    if submit_reset:
                        if pending and pending.code == code_in:
                            user = session.query(User).filter_by(email=st.session_state.forgot_email).first()
                            if user:
                                user.password = new_pass
                                session.delete(pending)
                                session.commit()
                                st.success("Contraseña actualizada correctamente.")
                                st.session_state.forgot_step = 1
                                st.session_state.auth_mode = 'login'
                                st.rerun()
                        else:
                            st.error("Código incorrecto.")
                session.close()

            if st.button("Volver al Login"):
                st.session_state.forgot_step = 1
                st.session_state.auth_mode = 'login'
                st.rerun()

def render_page_header(title):
    img_b64 = get_img_as_base64("assets/logo_mre.png")
    st.markdown(f"""
        <div style="display: flex; flex-direction: row; align-items: center; justify-content: flex-start; gap: 15px; margin-bottom: 2rem;">
            <img src="data:image/png;base64,{img_b64}" style="width: 25vw; height: auto; object-fit: contain;">
            <h1 style="margin: 0; padding: 0; border: none; font-size: 2.2rem; color: #333;">{title}</h1>
        </div>
        <hr style="margin-top: 0.5rem; margin-bottom: 2rem; border-top: 2px solid #B91D2C;">
    """, unsafe_allow_html=True)

def module_home():
    render_page_header("")
    st.markdown(f"Hola **{st.session_state.user}**, bienvenido al Portal de Inteligencia Artificial.")
    
    # Calcular Métricas
    session = get_learning_session()
    
    # Métricas de Aprendizaje
    # Total preguntas respondidas correctamente por el usuario
    # Notas: Esto cuenta intentos correctos totales. En producción idealmente filtraríamos por 'distinct question_id'
    results = session.query(QuizResult).filter_by(username=st.session_state.user, is_correct=1).all()
    # Usamos un set para contar preguntas únicas respondidas correctamente
    unique_correct = len(set([r.question_id for r in results]))
    
    # Total de preguntas únicas en el sistema (Hardcoded por ahora = 1)
    total_questions = 1 
    
    session.close()
    
    # Métricas de Herramientas (Hardcoded por ahora = 2 activas + 3 externas = 5)
    total_tools = 5
    
    # Dashboard Cards
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown(f"""
        <div style="background-color: white; padding: 20px; border-radius: 10px; border-left: 5px solid #B91D2C; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 10px;">
            <h3 style="margin-top:0; color: #333;">🎓 Aprendizaje IA</h3>
            <p style="font-size: 1.1rem; color: #666;">Tu progreso en los módulos educativos.</p>
            <div style="font-size: 2.5rem; font-weight: bold; color: #333;">
                {unique_correct}/{total_questions}
            </div>
            <p style="font-size: 0.9rem; color: #888;">Respuestas Correctas / Total Preguntas</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Botón de navegación (Simulando un enlace)
        st.markdown('<style>div[data-testid="column"] button {width: 100%;}</style>', unsafe_allow_html=True)
        if st.button("👉 Ir a Aprendizaje", key="btn_home_learn"):
            st.session_state.current_page = "learning"
            st.rerun()
        
    with col2:
        st.markdown(f"""
        <div style="background-color: white; padding: 20px; border-radius: 10px; border-left: 5px solid #B91D2C; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 10px;">
            <h3 style="margin-top:0; color: #333;">🛠️ Herramientas AI</h3>
            <p style="font-size: 1.1rem; color: #666;">Aplicaciones disponibles para tu uso.</p>
            <div style="font-size: 2.5rem; font-weight: bold; color: #333;">
                {total_tools}
            </div>
            <p style="font-size: 0.9rem; color: #888;">Mini-aplicaciones activas</p>
        </div>
        """, unsafe_allow_html=True)
        
        if st.button("👉 Ir a Herramientas", key="btn_home_tools"):
            st.session_state.current_page = "support"
            st.session_state.active_tool = None
            st.rerun()

def module_learning():
    render_page_header("Aprendizaje de IA")

    st.markdown("### 🎓 Introducción a la IA Generativa")
    
    # Contenido de la Lección
    st.markdown("""
    <div class='card'>
        <p><strong>Lección 1: Fundamentos de los LLMs</strong></p>
        <p>Los Modelos de Lenguaje Grande (LLMs) son algoritmos de aprendizaje profundo que pueden reconocer, resumir, traducir, predecir y generar texto basados en el conocimiento adquirido de conjuntos de datos masivos.</p>
        <p>En el contexto diplomático, estas herramientas pueden asistir en:</p>
        <ul>
            <li>Redacción de borradores de notas verbales y comunicados.</li>
            <li>Análisis de sentimiento en prensa extranjera.</li>
            <li>Traducción rápida de documentos de trabajo (no oficiales).</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")

    # Sección: Autoevaluación
    st.subheader("✍️ Autoevaluación de la Lección")
    col_quiz, _ = st.columns([1, 1])
    with col_quiz:
        q1 = st.radio("¿Qué significa 'GPT'?", ["Generative Pre-trained Transformer", "General Python Tool", "Google Processing Text"], key="q1_learn", index=None)
        if st.button("Validar Respuesta", key="btn_q1"):
            session = get_learning_session()
            if not q1:
                st.warning("Por favor, selecciona una respuesta antes de validar.")
            elif q1 == "Generative Pre-trained Transformer":
                st.success("¡Correcto! Es la arquitectura base de los modelos modernos.")
                # Guardar resultado positivo
                # Verificar primero si ya existe un resultado correcto para no duplicar en el dashboard
                existing = session.query(QuizResult).filter_by(username=st.session_state.user, question_id="l1_q1", is_correct=1).first()
                if not existing:
                    res = QuizResult(username=st.session_state.user, question_id="l1_q1", is_correct=1)
                    session.add(res)
                    session.commit()
            else:
                st.error("Incorrecto. GPT se refiere a la arquitectura Transformer pre-entrenada.")
                # Guardar resultado negativo (opcional, para historial)
                res = QuizResult(username=st.session_state.user, question_id="l1_q1", is_correct=0)
                session.add(res)
                session.commit()
            session.close()

    st.markdown("---")

    # Sección: Comentarios (Learning)
    st.subheader("💬 Comentarios y Debates")
    
    # Layout más angosto para comentarios (Alineado a la izquierda)
    col_comments, _ = st.columns([0.65, 0.35])
    
    with col_comments:
        # Formulario nuevo comentario
        with st.form("new_comment_learning"):
            txt = st.text_area("Comparte tus dudas o aportes sobre esta lección:")
            submitted = st.form_submit_button("Publicar Comentario")
            if submitted and txt:
                session = get_learning_session()
                new_comment = LearningComment(username=st.session_state.user, content=txt)
                session.add(new_comment)
                session.commit()
                session.close()
                st.success("Comentario publicado")
                st.rerun()
        
        # Listar comentarios
        st.markdown("#### Comentarios Recientes")
        session = get_learning_session()
        comments = session.query(LearningComment).order_by(LearningComment.timestamp.desc()).limit(10).all()
        
        if not comments:
            st.info("Aún no hay comentarios en esta lección. ¡Sé el primero!")
            
        if 'editing_comment_id' not in st.session_state:
            st.session_state.editing_comment_id = None

        for c in comments:
            # Modo Edición
            if st.session_state.editing_comment_id == c.id:
                with st.container():
                    st.markdown(f"**Editando comentario ({c.timestamp.strftime('%d/%m/%Y %H:%M')}):**")
                    new_content = st.text_area("Editar comentario", value=c.content, key=f"txt_{c.id}")
                    
                    c_save, c_cancel = st.columns(2)
                    if c_save.button("💾 Guardar", key=f"save_{c.id}", use_container_width=True):
                        c.content = new_content
                        session.commit()
                        st.session_state.editing_comment_id = None
                        session.close()
                        st.success("Actualizado")
                        st.rerun()
                        
                    if c_cancel.button("❌ Cancelar", key=f"cancel_{c.id}", use_container_width=True):
                        st.session_state.editing_comment_id = None
                        session.close()
                        st.rerun()
                st.markdown("---")
            
            # Modo Visualización
            else:
                st.markdown(f"""
                <div style='background: #fff; padding: 15px; border-radius: 8px; margin-bottom: 5px; border: 1px solid #eee; box-shadow: 0 2px 4px rgba(0,0,0,0.05);'>
                    <div style="display:flex; justify-content:space-between; margin-bottom:5px;">
                        <strong>{c.username}</strong>
                        <small style='color:grey'>{c.timestamp.strftime('%d/%m/%Y %H:%M')}</small>
                    </div>
                    {c.content}
                </div>
                """, unsafe_allow_html=True)
                
                # Botones de acción solo si es el autor
                if st.session_state.user == c.username:
                    # Botones con texto
                    col_edit, col_del, _ = st.columns([0.2, 0.2, 0.6])
                    with col_edit:
                        if st.button("✏️ Editar", key=f"edit_{c.id}", help="Editar comentario"):
                            st.session_state.editing_comment_id = c.id
                            st.rerun()
                    with col_del:
                        if st.button("🗑️ Eliminar", key=f"del_{c.id}", help="Eliminar comentario"):
                            session.delete(c)
                            session.commit()
                            session.close()
                            st.success("Eliminado")
                            st.rerun()
                    st.markdown("<div style='margin-bottom: 10px;'></div>", unsafe_allow_html=True)
                else:
                     st.markdown("<div style='margin-bottom: 15px;'></div>", unsafe_allow_html=True)
        
        session.close()

def module_support():
    # Inicializar estado de herramienta activa si no existe
    if 'active_tool' not in st.session_state:
        st.session_state.active_tool = None

    render_page_header("Herramientas de Apoyo")
    
    # Vista de Aplicación Activa (Iframe)
    if st.session_state.active_tool == 'chatbot_consular':
        # Iframe a pantalla completa relativa
        components.iframe("https://chatbotx-production.up.railway.app/", height=700, scrolling=True)

    elif st.session_state.active_tool == 'automatizacion_reportes':
        # Iframe a pantalla completa relativa
        components.iframe("https://reportes-divian-production.up.railway.app/", height=700, scrolling=True)

    elif st.session_state.active_tool == 'doc_auditor':
        # Iframe a pantalla completa relativa
        components.iframe("https://doc-auditor-openai-production.up.railway.app/", height=700, scrolling=True)

    elif st.session_state.active_tool == 'doc_generator':
        # Iframe a pantalla completa relativa
        components.iframe("https://doc-generator-production-bc59.up.railway.app/", height=700, scrolling=True)

    elif st.session_state.active_tool == 'noticias_ia':
        # Iframe a pantalla completa relativa
        components.iframe("https://web-production-210a5.up.railway.app/", height=700, scrolling=True)

    # Vista de Galería (Default)
    else:
       
        
        # Estilo de tarjeta
        card_style = "background-color: white; padding: 20px; border-radius: 10px; border-left: 5px solid #B91D2C; box-shadow: 0 2px 5px rgba(0,0,0,0.1); height: 180px; display: flex; flex-direction: column; justify-content: space-between;"
        
        # Estilo del contenedor de icono
        def get_icon_html(icon, color):
            return f"""
            <div style="
                display: flex; 
                align-items: center; 
                justify-content: center; 
                width: 50px; 
                height: 50px; 
                background-color: {color}; 
                border-radius: 12px; 
                margin-bottom: 15px;
                font-size: 24px;
            ">
                {icon}
            </div>
            """

        # Layout Grid 2x2
        row1_col1, row1_col2 = st.columns(2)
        row2_col1, row2_col2 = st.columns(2)
        
        # --- FILA 1 ---
        with row1_col1:
             st.markdown(f"""
            <div style="{card_style}">
                <div>
                    <div style="display:flex; align-items:center; gap:15px; margin-bottom:10px;">
                        <div style="background:transparent; width:45px; height:45px; display:flex; align-items:center; justify-content:center; font-size:32px;">📰</div>
                        <h4 style="margin:0; color: #333;">Noticias IA</h4>
                    </div>
                    <p style="font-size: 0.9rem; color: #666;">Resumen de noticias con IA.</p>
                </div>
            </div>
            """, unsafe_allow_html=True)
             if st.button("Abrir Aplicación", key="btn_noticias"):
                st.session_state.active_tool = 'noticias_ia'
                st.rerun()

        with row1_col2:
            st.markdown(f"""
            <div style="{card_style}">
                <div>
                     <div style="display:flex; align-items:center; gap:15px; margin-bottom:10px;">
                        <div style="background:transparent; width:45px; height:45px; display:flex; align-items:center; justify-content:center; font-size:32px;">📄</div>
                        <h4 style="margin:0; color: #333;">Doc Generator</h4>
                    </div>
                    <p style="font-size: 0.9rem; color: #666;">Generador de documentos oficiales.</p>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Abrir Aplicación", key="btn_doc_generator"):
                st.session_state.active_tool = 'doc_generator'
                st.rerun()

        # --- FILA 2 ---
        with row2_col1:
            st.markdown(f"""
            <div style="{card_style}">
                <div>
                    <div style="display:flex; align-items:center; gap:15px; margin-bottom:10px;">
                        <div style="background:transparent; width:45px; height:45px; display:flex; align-items:center; justify-content:center; font-size:32px;">🔍</div>
                        <h4 style="margin:0; color: #333;">Doc Auditor</h4>
                    </div>
                    <p style="font-size: 0.9rem; color: #666;">Auditoría y análisis de documentos.</p>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Abrir Aplicación", key="btn_doc_auditor"):
                st.session_state.active_tool = 'doc_auditor'
                st.rerun()

        with row2_col2:
            st.markdown(f"""
            <div style="{card_style}">
                <div>
                     <div style="display:flex; align-items:center; gap:15px; margin-bottom:10px;">
                        <div style="background:transparent; width:45px; height:45px; display:flex; align-items:center; justify-content:center; font-size:32px;">🤖</div>
                        <h4 style="margin:0; color: #333;">ChatBox Consular</h4>
                    </div>
                    <p style="font-size: 0.9rem; color: #666;">Asistente virtual especializado en temas consulares.</p>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Abrir Aplicación", key="btn_chatbot"):
                st.session_state.active_tool = 'chatbot_consular'
                st.rerun()

        # --- FILA 3 ---
        row3_col1, row3_col2 = st.columns(2)
        with row3_col1:
            st.markdown(f"""
            <div style="{card_style}">
                <div>
                    <div style="display:flex; align-items:center; gap:15px; margin-bottom:10px;">
                        <div style="background:transparent; width:45px; height:45px; display:flex; align-items:center; justify-content:center; font-size:32px;">📊</div>
                        <h4 style="margin:0; color: #333;">Reportes Auto</h4>
                    </div>
                    <p style="font-size: 0.9rem; color: #666;">Automatización de reportes.</p>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Abrir Aplicación", key="btn_reportes"):
                st.session_state.active_tool = 'automatizacion_reportes'
                st.rerun()

def module_admin():
    render_page_header("Panel de Administración")
    
    st.subheader("Gestión de Usuarios")
    
    session = get_auth_session()
    users = session.query(User).all()
    
    # Tabla simple de usuarios
    for u in users:
        col1, col2, col3 = st.columns([1, 4, 2])
        with col1:
            st.write(f"ID: {u.id}")
        with col2:
            st.write(f"**{u.username}** ({u.email}) - Rol: {u.role}")
        with col3:
            if u.username != 'admin' and u.username != st.session_state.user:
                if st.button(f"Eliminar", key=f"del_{u.id}"):
                    session.delete(u)
                    session.commit()
                    st.success(f"Usuario {u.username} eliminado.")
                    st.rerun()
            else:
                st.caption("Protegido")
    
    session.close()

# --- MAIN APP FLOW ---
if not st.session_state.logged_in:
    login_page()
else:
    # --- LAYOUT PRINCIPAL CON SIDEBAR PERSONALIZADO ---
    
    # Estado del Sidebar
    if 'sidebar_expanded' not in st.session_state:
        st.session_state.sidebar_expanded = True
    
    # Definir anchos
    if st.session_state.sidebar_expanded:
        col_nav_width = 0.20
        col_content_width = 0.80
        btn_cls = "nav-btn-expanded"
    else:
        col_nav_width = 0.06
        col_content_width = 0.94
        btn_cls = "nav-btn-collapsed"
        
    col_nav, col_content = st.columns([col_nav_width, col_content_width], gap="small")
    
    # --- COLUMNA DE NAVEGACIÓN (IZQUIERDA) ---
    with col_nav:
        # Estilo para botón de navegación
        st.markdown("""
        <style>
            .stButton button {
                width: 100%;
                border-radius: 5px;
                border: none;
                text-align: left;
                padding-left: 15px;
            }
        </style>
        """, unsafe_allow_html=True)

        # Botones de Navegación del Sidebar
        
        # Botón Toggle (Colapsar/Expandir)
        # Usamos iconos Material Design
        toggle_icon_name = ":material/keyboard_double_arrow_left:" if st.session_state.sidebar_expanded else ":material/keyboard_double_arrow_right:"
        
        # Para el toggle, a veces es mejor un botón sin texto o con texto vacío si solo queremos el icono
        if st.button("Cerrar Menú" if st.session_state.sidebar_expanded else "", icon=toggle_icon_name, key="btn_toggle_sidebar"):
            st.session_state.sidebar_expanded = not st.session_state.sidebar_expanded
            st.rerun()
            
        st.markdown("---")

        # Logo removido del menú lateral a petición del usuario


        # Menú
        # Definir botones. Usamos un estado 'current_page'
        if 'current_page' not in st.session_state:
            st.session_state.current_page = 'home'

        def nav_button(label, icon_name, key_val, page_name):
            # En modo expandido mostramos label, en colapsado texto vacío (solo icono)
            btn_label = label if st.session_state.sidebar_expanded else ""
            
            # Estilo condicional (Simulado con type='primary' para activo)
            btn_type = "primary" if st.session_state.current_page == page_name else "secondary"
            
            # Usando el parámetro 'icon' nativo de Streamlit (requiere >=1.38 aprox)
            # Los iconos Material toman el color del texto del botón (Blanco por CSS)
            if st.button(btn_label, icon=icon_name, key=key_val, type=btn_type, use_container_width=True):
                st.session_state.current_page = page_name
                if page_name == 'support':
                    st.session_state.active_tool = None
                st.rerun()

        # Renderizar Botones (Iconos Material Design)
        nav_button("Inicio", ":material/home:", "nav_home", "home")
        nav_button("Aprendizaje IA", ":material/school:", "nav_learn", "learning")
        nav_button("Herramientas", ":material/build:", "nav_tools", "support")
        
        if st.session_state.get('role') == 'admin':
            nav_button("Administración", ":material/settings:", "nav_admin", "admin")
            
        st.markdown("---")
        
        logout_label = "Cerrar Sesión" if st.session_state.sidebar_expanded else ""
        if st.button(logout_label, icon=":material/logout:", key="logout_btn"):
             st.session_state.logged_in = False
             st.session_state.user = None
             st.session_state.role = None
             # Borrar Cookie
             cookie_manager.delete("active_user")
             st.rerun()

    # --- COLUMNA DE CONTENIDO (DERECHA) ---
    with col_content:
        # Renderizar módulo según selección
        if st.session_state.current_page == "home":
             module_home()
        elif st.session_state.current_page == "learning":
             module_learning()
        elif st.session_state.current_page == "support":
             module_support()
        elif st.session_state.current_page == "admin":
             module_admin()
