import os
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base
from datetime import datetime

# Definir rutas absolutas para persistencia
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# Asegurar que el directorio de datos existe
os.makedirs(DATA_DIR, exist_ok=True)

# Strings de conexión
AUTH_DB_URL = f"sqlite:///{os.path.join(DATA_DIR, 'auth.db')}"
LEARNING_DB_URL = f"sqlite:///{os.path.join(DATA_DIR, 'learning.db')}"
SUPPORT_DB_URL = f"sqlite:///{os.path.join(DATA_DIR, 'support.db')}"

# Bases Declarativas
BaseAuth = declarative_base()
BaseLearning = declarative_base()
BaseSupport = declarative_base()

# --- MODELOS AUTH ---
class User(BaseAuth):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(100), nullable=False) # En prod usar hash
    role = Column(String(20), default='user')

class VerificationCode(BaseAuth):
    __tablename__ = 'verification_codes'
    id = Column(Integer, primary_key=True)
    email = Column(String(100), unique=True, nullable=False)
    code = Column(String(6), nullable=False)
    password_hash = Column(String(100), nullable=False) # Guardamos la pass temporalmente
    timestamp = Column(DateTime, default=datetime.utcnow)

# --- MODELOS LEARNING ---
class LearningComment(BaseLearning):
    __tablename__ = 'comments'
    id = Column(Integer, primary_key=True)
    username = Column(String(50))
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

class QuizResult(BaseLearning):
    __tablename__ = 'quiz_results'
    id = Column(Integer, primary_key=True)
    username = Column(String(50))
    question_id = Column(String(50))
    is_correct = Column(Integer) # 1 for True, 0 for False
    timestamp = Column(DateTime, default=datetime.utcnow)

# --- MODELOS SUPPORT ---
class SupportComment(BaseSupport):
    __tablename__ = 'support_comments'
    id = Column(Integer, primary_key=True)
    username = Column(String(50)) # Usuario que hace la consulta
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

# --- ENGINES ---
auth_engine = create_engine(AUTH_DB_URL)
learning_engine = create_engine(LEARNING_DB_URL)
support_engine = create_engine(SUPPORT_DB_URL)

# --- SESSIONS ---
SessionAuth = sessionmaker(bind=auth_engine)
SessionLearning = sessionmaker(bind=learning_engine)
SessionSupport = sessionmaker(bind=support_engine)

def init_dbs():
    """Inicializa las tablas en las 3 bases de datos"""
    print("Inicializando Base de Datos de Autenticación...")
    BaseAuth.metadata.create_all(auth_engine)
    
    print("Inicializando Base de Datos de Aprendizaje...")
    BaseLearning.metadata.create_all(learning_engine)
    
    print("Inicializando Base de Datos de Soporte...")
    BaseSupport.metadata.create_all(support_engine)
    
    # Crear usuario admin por defecto si no existe
    session = SessionAuth()
    if not session.query(User).filter_by(username='admin').first():
        admin = User(username='admin', email='admin@rree.gob.pe', password='admin123', role='admin')
        session.add(admin)
        session.commit()
    session.close()

def get_auth_session():
    return SessionAuth()

def get_learning_session():
    return SessionLearning()

def get_support_session():
    return SessionSupport()
