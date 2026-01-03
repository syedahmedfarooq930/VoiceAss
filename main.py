import speech_recognition as sr
import pyttsx3
import requests
import datetime
import json
import smtplib
from email.message import EmailMessage
import os
import time


DEFAULT_CONFIG = {
    "assistant": {
        "name": "Jarvis",
        "wake_word": "jarvis",
        "voice_gender": "male",  # "male" or "female"
        "speech_rate": 150
    },
    "location": {
        "default_city": "Hyderabad",
        "country_code": "IN"
    },
    "services": {
        "weather_api_key": "your_openweathermap_api_key",
        "email": {
            "sender_email": "your_email@gmail.com",
            "sender_password": "your_app_password",
            "smtp_server": "smtp.gmail.com",
            "smtp_port": 587
        }
    },
    "responses": {
        "greeting": "Hello! I'm {name}. How can I assist you today?",
        "farewell": "Goodbye! Have a wonderful day!",
        "unknown_command": "I'm not sure how to help with that. Try asking about weather, time, or emails.",
        "common_phrases": {
            "who are you": "I'm {name}, your personal voice assistant.",
            "what can you do": "I can check weather, send emails, set reminders, tell time, and more!",
            "how are you": "I'm functioning optimally, thank you for asking!",
            "thank you": "You're welcome!",
            "what's your name": "I'm {name}, at your service!"
        }
    }
}

def load_or_create_config():
    config_path = "assistant_config.json"
    if not os.path.exists(config_path):
        with open(config_path, 'w') as f:
            json.dump(DEFAULT_CONFIG, f, indent=4)
        print(f"Created new config file at {config_path}")
        return DEFAULT_CONFIG
    
    with open(config_path) as f:
        config = json.load(f)
        # Merge with default config to ensure all keys exist
        for section in DEFAULT_CONFIG:
            if section not in config:
                config[section] = DEFAULT_CONFIG[section]
            elif section == "responses":
                for subsection in DEFAULT_CONFIG[section]:
                    if subsection not in config[section]:
                        config[section][subsection] = DEFAULT_CONFIG[section][subsection]
        return config

config = load_or_create_config()


engine = pyttsx3.init()
voices = engine.getProperty('voices')

# Set voice gender
if config["assistant"]["voice_gender"].lower() == "female" and len(voices) > 1:
    engine.setProperty('voice', voices[1].id)
else:
    engine.setProperty('voice', voices[0].id)

# Set speech rate
engine.setProperty('rate', config["assistant"]["speech_rate"])

def speak(text):
    """Convert text to speech with error handling"""
    try:
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print(f"Speech error: {e}")


recognizer = sr.Recognizer()
microphone = sr.Microphone()

def listen(timeout=5, phrase_time_limit=8):
    """Listen for voice input with error handling"""
    with microphone as source:
        print("\n🔈 Listening...")
        recognizer.adjust_for_ambient_noise(source)
        try:
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
            print("🔄 Processing...")
            text = recognizer.recognize_google(audio)
            print(f"🎤 You said: {text}")
            return text.lower()
        except sr.WaitTimeoutError:
            print("⌛ Listening timeout")
            return ""
        except sr.UnknownValueError:
            print("❌ Could not understand audio")
            return ""
        except sr.RequestError as e:
            print(f"🌐 API Error: {e}")
            speak("I'm having trouble connecting to the speech service.")
            return ""
        except Exception as e:
            print(f"⚠️ Unexpected error: {e}")
            return ""


def get_weather(city=None):
    """Fetch weather data from OpenWeatherMap"""
    city = city or config["location"]["default_city"]
    api_key = config["services"]["weather_api_key"]
    
    if api_key == "your_openweathermap_api_key":
        speak("Please configure your weather API key first.")
        return
    
    url = f"https://api.openweathermap.org/data/2.5/weather?q={city},{config['location']['country_code']}&appid={api_key}&units=metric"
    
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        
        temp = data['main']['temp']
        feels_like = data['main']['feels_like']
        description = data['weather'][0]['description']
        humidity = data['main']['humidity']
        
        weather_report = (
            f"Current weather in {city}: "
            f"{description}, temperature is {temp:.1f}°C, "
            f"feels like {feels_like:.1f}°C, "
            f"humidity {humidity}%."
        )
        speak(weather_report)
    except requests.exceptions.RequestException as e:
        print(f"Weather API error: {e}")
        speak("Sorry, I couldn't fetch the weather information. Please check your internet connection.")
    except KeyError:
        speak("Sorry, I couldn't interpret the weather data. Please try another city.")

def send_email(to, subject, body):
    """Send email using SMTP"""
    email_config = config["services"]["email"]
    
    if email_config["sender_email"] == "your_email@gmail.com":
        speak("Please configure your email settings first.")
        return
    
    try:
        msg = EmailMessage()
        msg['From'] = email_config["sender_email"]
        msg['To'] = to
        msg['Subject'] = subject
        msg.set_content(body)

        with smtplib.SMTP(email_config["smtp_server"], email_config["smtp_port"]) as server:
            server.starttls()
            server.login(email_config["sender_email"], email_config["sender_password"])
            server.send_message(msg)
        
        speak("Email sent successfully!")
    except Exception as e:
        print(f"Email error: {e}")
        speak("Sorry, I couldn't send the email. Please check your email configuration.")

def tell_time():
    """Speak the current time"""
    current_time = datetime.datetime.now().strftime("%I:%M %p")
    speak(f"The current time is {current_time}")

def set_reminder(reminder_text):
    """Save reminder to file"""
    if not reminder_text:
        speak("I didn't hear what to remind you about.")
        return
    
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        with open("reminders.txt", "a") as f:
            f.write(f"[{timestamp}] {reminder_text}\n")
        speak(f"I'll remind you: {reminder_text}")
    except IOError as e:
        print(f"Reminder error: {e}")
        speak("Sorry, I couldn't save that reminder.")


def process_command(command):
    """Handle recognized voice commands"""
    if not command:
        return False
    
    assistant_name = config["assistant"]["name"].lower()
    wake_word = config["assistant"]["wake_word"].lower()
    
    # Check common phrases first
    common_phrases = config["responses"]["common_phrases"]
    for phrase, response in common_phrases.items():
        if phrase in command:
            speak(response.format(name=assistant_name))
            return True
    
    # Check if wake word is present (anywhere in command)
    if wake_word not in command and assistant_name not in command:
        return False
    
    # Process commands requiring wake word
    if "weather" in command:
        if "in" in command:
            city = command.split("in")[-1].strip()
            get_weather(city)
        else:
            get_weather()
        return True
    
    elif "time" in command or "what time" in command:
        tell_time()
        return True
    
    elif "email" in command or "send email" in command:
        speak("Who should I send the email to? Please say the email address.")
        recipient = listen()
        if not recipient:
            return True
        
        speak("What should be the subject?")
        subject = listen()
        if not subject:
            return True
        
        speak("What's the message content?")
        content = listen()
        if not content:
            return True
        
        send_email(recipient, subject, content)
        return True
    
    elif "remind" in command or "reminder" in command:
        speak("What should I remind you about?")
        reminder = listen()
        set_reminder(reminder)
        return True
    
    elif "exit" in command or "goodbye" in command or "stop" in command:
        speak(config["responses"]["farewell"])
        exit()
    
    return False


def main():
    """Main assistant loop"""
    assistant_name = config["assistant"]["name"]
    wake_word = config["assistant"]["wake_word"]
    
    # Initial greeting
    greeting = config["responses"]["greeting"].format(name=assistant_name)
    speak(greeting)
    
    print(f"\nAssistant Name: {assistant_name}")
    print(f"Wake Word: '{wake_word}'")
    print("Try saying:")
    print(f"- '{wake_word} what's the weather'")
    print(f"- '{wake_word} what time is it'")
    print(f"- 'how are you'")
    print(f"- 'what can you do'")
    print("Press Ctrl+C to exit\n")
    
    while True:
        try:
            command = listen()
            if command:
                if not process_command(command):
                    speak(config["responses"]["unknown_command"])
        except KeyboardInterrupt:
            speak(config["responses"]["farewell"])
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(1)

if __name__ == "__main__":
    main()