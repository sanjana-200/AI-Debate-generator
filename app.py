from flask import Flask, request, jsonify, render_template, session
import secrets
import random
from datetime import datetime, timedelta
import base64
import io
import os
import platform

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)
app.permanent_session_lifetime = timedelta(days=1)

# Check if gTTS and pyttsx3 are available
try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False
    print("⚠️ gTTS not installed. Online voice generation disabled.")

try:
    import pyttsx3
    TTS_ENGINE_AVAILABLE = True
    # Initialize TTS engine (offline)
    tts_engine = pyttsx3.init()
    voices = tts_engine.getProperty('voices')
except:
    TTS_ENGINE_AVAILABLE = False
    print("⚠️ pyttsx3 not available. Offline TTS disabled.")

# Debate Personas with voice settings
PERSONAS = {
    "philosopher": {
        "name": "Socrates 2.0",
        "style": "Philosophical questioning",
        "icon": "fa-brain",
        "color": "#9333ea",
        "intro": "Let us examine this topic through the lens of pure reason...",
        "voice_rate": 150,
        "voice_volume": 0.9,
        "gender": "male"
    },
    "lawyer": {
        "name": "Justice Eagle",
        "style": "Legal reasoning",
        "icon": "fa-gavel",
        "color": "#2563eb",
        "intro": "Based on the evidence and precedents, I must argue that...",
        "voice_rate": 180,
        "voice_volume": 1.0,
        "gender": "female"
    },
    "scientist": {
        "name": "Professor Logic",
        "style": "Data & evidence",
        "icon": "fa-flask",
        "color": "#16a34a",
        "intro": "The empirical data clearly indicates that...",
        "voice_rate": 160,
        "voice_volume": 0.85,
        "gender": "male"
    },
    "politician": {
        "name": "Senator Rhetoric",
        "style": "Persuasive speech",
        "icon": "fa-landmark",
        "color": "#dc2626",
        "intro": "My fellow citizens, let me speak plainly about...",
        "voice_rate": 170,
        "voice_volume": 1.0,
        "gender": "male"
    },
    "comedian": {
        "name": "Laughing Logic",
        "style": "Humor with truth",
        "icon": "fa-laugh",
        "color": "#f59e0b",
        "intro": "You know what's funny about this topic? Let me tell you...",
        "voice_rate": 190,
        "voice_volume": 0.95,
        "gender": "male"
    }
}

# Multi-language support
LANGUAGES = {
    "en": {"name": "English", "code": "en", "flag": "🇺🇸", "tts_lang": "en"},
    "es": {"name": "Spanish", "code": "es", "flag": "🇪🇸", "tts_lang": "es"},
    "fr": {"name": "French", "code": "fr", "flag": "🇫🇷", "tts_lang": "fr"},
    "de": {"name": "German", "code": "de", "flag": "🇩🇪", "tts_lang": "de"},
    "it": {"name": "Italian", "code": "it", "flag": "🇮🇹", "tts_lang": "it"},
    "pt": {"name": "Portuguese", "code": "pt", "flag": "🇵🇹", "tts_lang": "pt"},
    "ru": {"name": "Russian", "code": "ru", "flag": "🇷🇺", "tts_lang": "ru"},
    "ja": {"name": "Japanese", "code": "ja", "flag": "🇯🇵", "tts_lang": "ja"},
    "zh": {"name": "Chinese", "code": "zh", "flag": "🇨🇳", "tts_lang": "zh"},
    "hi": {"name": "Hindi", "code": "hi", "flag": "🇮🇳", "tts_lang": "hi"}
}

# Debate Formats
FORMATS = {
    "standard": "⚔️ Classic Debate",
    "rap_battle": "🎤 Rap Battle",
    "court_case": "⚖️ Court Case",
    "poetry_slam": "📜 Poetry Slam"
}

# Multi-language argument templates
ARGUMENT_TEMPLATES = {
    "en": {
        "pro": [
            "The fundamental truth about {topic} is that it represents progress.",
            "Evidence strongly supports that {topic} will benefit society.",
            "History shows us that embracing {topic} leads to positive outcomes."
        ],
        "con": [
            "The critical flaw in {topic} is that it ignores fundamental human nature.",
            "Historical evidence warns us against rushing into {topic}.",
            "The hidden costs of {topic} far outweigh any potential benefits."
        ]
    },
    "es": {
        "pro": [
            "La verdad fundamental sobre {topic} es que representa progreso.",
            "La evidencia respalda firmemente que {topic} beneficiará a la sociedad.",
            "La historia nos muestra que adoptar {topic} conduce a resultados positivos."
        ],
        "con": [
            "El defecto crítico de {topic} es que ignora la naturaleza humana fundamental.",
            "La evidencia histórica nos advierte contra apresurarnos a {topic}.",
            "Los costos ocultos de {topic} superan cualquier beneficio potencial."
        ]
    },
    "fr": {
        "pro": [
            "La vérité fondamentale sur {topic} est qu'il représente le progrès.",
            "Les preuves soutiennent fortement que {topic} bénéficiera à la société.",
            "L'histoire nous montre que l'adoption de {topic} mène à des résultats positifs."
        ],
        "con": [
            "Le défaut critique de {topic} est qu'il ignore la nature humaine fondamentale.",
            "Les preuves historiques nous mettent en garde contre la précipitation vers {topic}.",
            "Les coûts cachés de {topic} dépassent de loin les avantages potentiels."
        ]
    },
    "de": {
        "pro": [
            "Die grundlegende Wahrheit über {topic} ist, dass es Fortschritt darstellt.",
            "Beweise unterstützen stark, dass {topic} der Gesellschaft nutzen wird.",
            "Die Geschichte zeigt uns, dass die Annahme von {topic} zu positiven Ergebnissen führt."
        ],
        "con": [
            "Der kritische Fehler von {topic} ist, dass es die grundlegende menschliche Natur ignoriert.",
            "Historische Beweise warnen uns davor, {topic} zu überstürzen.",
            "Die versteckten Kosten von {topic} überwiegen bei weitem jeden potenziellen Nutzen."
        ]
    }
}

# Store debates and votes
debates_db = {}
votes_db = {}

@app.route('/')
def home():
    return render_template("index.html")

@app.route('/api/personas', methods=['GET'])
def get_personas():
    return jsonify(PERSONAS)

@app.route('/api/languages', methods=['GET'])
def get_languages():
    return jsonify(LANGUAGES)

@app.route('/api/formats', methods=['GET'])
def get_formats():
    return jsonify(FORMATS)

@app.route('/api/generate_voice', methods=['POST'])
def generate_voice():
    """Generate text-to-speech audio"""
    data = request.json
    text = data.get('text', '')
    persona = data.get('persona', 'philosopher')
    lang = data.get('lang', 'en')
    
    if not text:
        return jsonify({"error": "No text provided"}), 400
    
    # Try online TTS first (gTTS)
    if GTTS_AVAILABLE:
        try:
            tts = gTTS(text=text, lang=lang, slow=False)
            audio_bytes = io.BytesIO()
            tts.write_to_fp(audio_bytes)
            audio_base64 = base64.b64encode(audio_bytes.getvalue()).decode('utf-8')
            
            return jsonify({
                "success": True,
                "audio": audio_base64,
                "format": "mp3",
                "method": "online"
            })
        except Exception as e:
            print(f"Online TTS failed: {e}")
    
    # Fallback to offline TTS
    if TTS_ENGINE_AVAILABLE:
        try:
            # Configure voice based on persona
            persona_config = PERSONAS.get(persona, PERSONAS['philosopher'])
            tts_engine.setProperty('rate', persona_config['voice_rate'])
            tts_engine.setProperty('volume', persona_config['voice_volume'])
            
            # Generate speech to file
            filename = f"temp_audio_{secrets.token_hex(4)}.wav"
            tts_engine.save_to_file(text, filename)
            tts_engine.runAndWait()
            
            # Read file and encode
            with open(filename, 'rb') as f:
                audio_base64 = base64.b64encode(f.read()).decode('utf-8')
            
            # Clean up
            os.remove(filename)
            
            return jsonify({
                "success": True,
                "audio": audio_base64,
                "format": "wav",
                "method": "offline"
            })
        except Exception as e:
            print(f"Offline TTS failed: {e}")
    
    # If both fail, return error but frontend will use browser TTS
    return jsonify({
        "success": False,
        "error": "Voice generation unavailable",
        "use_fallback": True
    })

@app.route('/api/generate', methods=['POST'])
def generate_debate():
    data = request.json
    topic = data.get("topic", "").strip()
    pro_persona = data.get("pro_persona", "philosopher")
    con_persona = data.get("con_persona", "lawyer")
    format_type = data.get("format", "standard")
    difficulty = data.get("difficulty", "medium")
    language = data.get("language", "en")

    if not topic:
        return jsonify({"error": "Topic required"}), 400

    # Generate debate ID
    debate_id = secrets.token_hex(8)
    
    # Generate based on format
    if format_type == "rap_battle":
        debate = generate_rap_battle(topic, pro_persona, con_persona, language)
    elif format_type == "court_case":
        debate = generate_court_case(topic, pro_persona, con_persona, language)
    elif format_type == "poetry_slam":
        debate = generate_poetry_slam(topic, pro_persona, con_persona, language)
    else:
        debate = generate_standard_debate(topic, pro_persona, con_persona, difficulty, language)

    # Add metadata
    debate['id'] = debate_id
    debate['analytics'] = generate_analytics()
    debate['strategies'] = generate_strategies(language)
    debate['language'] = language
    
    # Store debate
    debates_db[debate_id] = debate
    votes_db[debate_id] = {"pro": 0, "con": 0, "total": 0}
    
    return jsonify(debate)

def generate_standard_debate(topic, pro_persona, con_persona, difficulty, language):
    pro = PERSONAS[pro_persona]
    con = PERSONAS[con_persona]
    
    # Get templates for selected language
    templates = ARGUMENT_TEMPLATES.get(language, ARGUMENT_TEMPLATES['en'])
    
    # Set number of arguments based on difficulty
    if difficulty == "easy":
        num_args = 3
    elif difficulty == "hard":
        num_args = 5
    else:
        num_args = 4
    
    # Generate arguments
    pro_args = []
    con_args = []
    
    for i in range(num_args):
        # Pro arguments
        pro_template = random.choice(templates['pro'])
        pro_arg = pro_template.format(topic=topic)
        pro_args.append(pro_arg)
        
        # Con arguments
        con_template = random.choice(templates['con'])
        con_arg = con_template.format(topic=topic)
        con_args.append(con_arg)
    
    return {
        "topic": topic,
        "format": "standard",
        "difficulty": difficulty,
        "pro": {
            "persona": pro['name'],
            "style": pro['style'],
            "intro": pro['intro'],
            "arguments": pro_args,
            "color": pro['color']
        },
        "con": {
            "persona": con['name'],
            "style": con['style'],
            "intro": con['intro'],
            "arguments": con_args,
            "color": con['color']
        }
    }

def generate_rap_battle(topic, pro_persona, con_persona, language):
    pro = PERSONAS[pro_persona]
    con = PERSONAS[con_persona]
    
    # Multi-language rap lines
    rap_templates = {
        "en": {
            "pro": [
                f"(🎤 DJ drops the beat)",
                f"Yo, check the mic, let's go!",
                f"Topic: {topic}, let me break it down",
                f"I'm the illest debater in this town",
                f"The truth about {topic}, that's the deal!",
                f"(Crowd goes wild!)"
            ],
            "con": [
                f"(🎤 Con takes the mic)",
                f"Hold up, let me put some sense in it",
                f"{topic}? That's not how it's meant to be",
                f"Your rhymes are weak, your facts are wrong",
                f"I'll send your weak arguments back!",
                f"(Beat drops!)"
            ]
        },
        "es": {
            "pro": [
                f"(🎤 El DJ suelta el beat)",
                f"¡Yo, check the mic, vamos allá!",
                f"Tema: {topic}, déjame explicarlo",
                f"Soy el mejor debatiente de la ciudad",
                f"¡La verdad sobre {topic}, eso es real!",
                f"(¡El público enloquece!)"
            ],
            "con": [
                f"(🎤 El Con toma el mic)",
                f"Espera, déjame poner sentido",
                f"¿{topic}? Así no es como debe ser",
                f"Tus rimas son débiles, tus datos son falsos",
                f"¡Devolveré tus débiles argumentos!",
                f"(¡El beat cae!)"
            ]
        }
    }
    
    templates = rap_templates.get(language, rap_templates['en'])
    
    return {
        "topic": topic,
        "format": "rap_battle",
        "pro": {
            "persona": pro['name'],
            "verses": templates['pro'],
            "color": pro['color']
        },
        "con": {
            "persona": con['name'],
            "verses": templates['con'],
            "color": con['color']
        }
    }

def generate_court_case(topic, pro_persona, con_persona, language):
    pro = PERSONAS[pro_persona]
    con = PERSONAS[con_persona]
    
    court_templates = {
        "en": {
            "judge": "Honorable Justice AI",
            "bailiff": "All rise! The court is now in session.",
            "pro_opening": f"Your Honor, the evidence clearly shows that {topic} is necessary.",
            "con_opening": f"Your Honor, the defense will prove that {topic} has been misunderstood."
        },
        "es": {
            "judge": "Honorable Juez IA",
            "bailiff": "¡Todos de pie! La corte está en sesión.",
            "pro_opening": f"Su Señoría, la evidencia muestra que {topic} es necesario.",
            "con_opening": f"Su Señoría, la defensa probará que {topic} ha sido malinterpretado."
        }
    }
    
    templates = court_templates.get(language, court_templates['en'])
    
    return {
        "topic": topic,
        "format": "court_case",
        "court": {
            "judge": templates['judge'],
            "bailiff": templates['bailiff'],
            "courtroom": "Supreme Debate Court"
        },
        "pro": {
            "role": "Prosecution",
            "persona": pro['name'],
            "opening": templates['pro_opening'],
            "witness": f"Expert witness testifies that {topic} has overwhelming support.",
            "evidence": f"Exhibit A: 87% positive outcomes for {topic}.",
            "closing": f"The prosecution rests.",
            "color": pro['color']
        },
        "con": {
            "role": "Defense",
            "persona": con['name'],
            "opening": templates['con_opening'],
            "cross": f"The defense cross-examines the witness about {topic}.",
            "evidence": f"Exhibit B: Historical concerns about {topic}.",
            "closing": f"The defense rests.",
            "color": con['color']
        }
    }

def generate_poetry_slam(topic, pro_persona, con_persona, language):
    pro = PERSONAS[pro_persona]
    con = PERSONAS[con_persona]
    
    pro_poem = f"In favor of {topic}, I speak tonight,\nA vision of progress, burning bright.\nThe evidence is clear for all to see,\n{topic} is the future, come with me!"
    
    con_poem = f"Against {topic}, I must protest,\nNot everything that glitters passes test.\nConsider the costs we cannot see,\n{topic} may not be the key."
    
    return {
        "topic": topic,
        "format": "poetry_slam",
        "pro": {
            "poet": pro['name'],
            "poem": pro_poem,
            "color": pro['color']
        },
        "con": {
            "poet": con['name'],
            "poem": con_poem,
            "color": con['color']
        }
    }

@app.route('/api/vote', methods=['POST'])
def vote_debate():
    """Handle user votes on debates"""
    data = request.json
    debate_id = data.get('debate_id')
    vote_side = data.get('side')
    user_id = request.remote_addr
    
    if not debate_id or not vote_side:
        return jsonify({"error": "Missing data"}), 400
    
    if debate_id not in votes_db:
        return jsonify({"error": "Debate not found"}), 404
    
    # Check if user already voted
    vote_key = f"{debate_id}_{user_id}"
    if 'votes' not in session:
        session['votes'] = {}
    
    if vote_key in session['votes']:
        return jsonify({"error": "Already voted", "already_voted": True}), 400
    
    # Record vote
    votes_db[debate_id][vote_side] += 1
    votes_db[debate_id]['total'] += 1
    session['votes'][vote_key] = vote_side
    session.modified = True
    
    return jsonify({
        "success": True,
        "votes": votes_db[debate_id],
        "percentage": {
            "pro": round((votes_db[debate_id]['pro'] / votes_db[debate_id]['total']) * 100, 1) if votes_db[debate_id]['total'] > 0 else 0,
            "con": round((votes_db[debate_id]['con'] / votes_db[debate_id]['total']) * 100, 1) if votes_db[debate_id]['total'] > 0 else 0
        }
    })

@app.route('/api/vote_stats/<debate_id>', methods=['GET'])
def get_vote_stats(debate_id):
    """Get voting statistics for a debate"""
    if debate_id not in votes_db:
        return jsonify({"error": "Debate not found"}), 404
    
    votes = votes_db[debate_id]
    return jsonify({
        "votes": votes,
        "percentage": {
            "pro": round((votes['pro'] / votes['total']) * 100, 1) if votes['total'] > 0 else 0,
            "con": round((votes['con'] / votes['total']) * 100, 1) if votes['total'] > 0 else 0
        }
    })

def generate_analytics():
    """Generate random analytics"""
    return {
        "passion": random.randint(70, 98),
        "logic": random.randint(65, 95),
        "balance": random.randint(75, 98),
        "complexity": random.randint(60, 92),
        "persuasion": random.randint(70, 96)
    }

def generate_strategies(language):
    """Generate counter strategies in different languages"""
    strategies_db = {
        "en": [
            {
                "name": "Straw Man Fallacy",
                "desc": "Attack a weaker version of their argument.",
                "example": "They support change? They want to destroy everything!"
            },
            {
                "name": "Evidence Check",
                "desc": "Question the validity of their sources.",
                "example": "Where's the peer-reviewed research for that claim?"
            },
            {
                "name": "Emotional Appeal",
                "desc": "Connect with audience values.",
                "example": "Think about what this means for our children."
            }
        ],
        "es": [
            {
                "name": "Falacia del Hombre de Paja",
                "desc": "Ataca una versión más débil de su argumento.",
                "example": "¿Apoyan el cambio? ¡Quieren destruirlo todo!"
            },
            {
                "name": "Verificación de Evidencia",
                "desc": "Cuestiona la validez de sus fuentes.",
                "example": "¿Dónde está la investigación revisada por pares?"
            }
        ]
    }
    
    strategies = strategies_db.get(language, strategies_db['en'])
    return random.sample(strategies, min(3, len(strategies)))

@app.route('/api/save', methods=['POST'])
def save_debate():
    data = request.json
    
    if 'history' not in session:
        session['history'] = []
    
    session['history'].append({
        'id': data.get('id', secrets.token_hex(4)),
        'topic': data.get('topic', 'Unknown Topic'),
        'format': data.get('format', 'standard'),
        'time': datetime.now().strftime("%Y-%m-%d %H:%M"),
        'preview': data.get('preview', '')[:50] + '...'
    })
    
    if len(session['history']) > 15:
        session['history'] = session['history'][-15:]
    
    return jsonify({"success": True, "history": session['history']})

@app.route('/api/history', methods=['GET'])
def get_history():
    return jsonify(session.get('history', []))

@app.route('/api/clear_history', methods=['POST'])
def clear_history():
    session['history'] = []
    return jsonify({"success": True})

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 DebateDuel AI Starting...")
    print("=" * 50)
    print("\n📝 Available at:")
    print("   ➜ Local:   http://127.0.0.1:5000")
    print("   ➜ Network: http://192.168.1.x:5000 (check your IP)\n")
    print("⚙️  Features:")
    print(f"   ➜ Online TTS (gTTS): {'✅ Available' if GTTS_AVAILABLE else '❌ Not installed'}")
    print(f"   ➜ Offline TTS: {'✅ Available' if TTS_ENGINE_AVAILABLE else '❌ Not installed'}")
    print("   ➜ Multi-language: 10 languages supported")
    print("   ➜ Voting System: Active")
    print("\n" + "=" * 50)
    
    # Run on all available interfaces with correct host
    app.run(debug=True, host='127.0.0.1', port=5000)