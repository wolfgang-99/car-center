from livekit.agents import Agent, AgentSession, JobContext, WorkerOptions, cli, llm, ConversationItemAddedEvent, RoomInputOptions
from livekit.plugins import deepgram, groq, cartesia, silero, noise_cancellation
from livekit import rtc
from livekit.plugins.turn_detector.multilingual import MultilingualModel
import asyncio
import logging
import json
from dotenv import load_dotenv
load_dotenv()

from api import AssistantFnc
from prompts import WELCOME_MESSAGE, INSTRUCTIONS, LOOKUP_VIN_MESSAGE

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Track report state globally
report_text = []
is_dictating = False
current_section = None


async def entrypoint(ctx: JobContext):
    """Main entrypoint for the call center Agent"""
    
    global report_text, is_dictating, current_section
    
    logger.info(f"🏥 Starting Agent for room: {ctx.room.name}")
    
    # Connect to the room
    await ctx.connect()
    
    
    assistant_fnc = AssistantFnc() 
    # Create the agent 
    agent = Agent(instructions=INSTRUCTIONS, tools=[assistant_fnc.lookup_car, assistant_fnc.get_car_details,
                                                    assistant_fnc.create_car])
    
    # Create the session 
    session = AgentSession(
        stt=deepgram.STT(
            model="nova-3",
            language="en-US",
            smart_format=True,
        ),
        llm=groq.LLM(model="llama-3.3-70b-versatile"),
        # tts=deepgram.TTS(model="deepgram/aura-2", voice="athena",),
        tts=cartesia.TTS(voice="79a125e8-cd45-4c13-8a67-188112f4dd22"),
        turn_detection=MultilingualModel(),
        
    )
    
    # Helper function to send data to web client
    async def send_to_client(data):
        try:
            payload = json.dumps(data).encode()
            logger.info(f"📤 Sending to client: {data}")
            await ctx.room.local_participant.publish_data(
                payload=payload,
                reliable=True
            )
            logger.info(f"✅ Data sent successfully")
        except Exception as e:
            logger.error(f"❌ Error sending data: {e}")


    @session.on("conversation_item_added")
    def on_conversation_item_added(event: ConversationItemAddedEvent):
        # We only want to handle user input here, not the agent's replies
        if event.item.role == "user":
            # logger.info(f"🔔 User speech committed: {event.item.text_content}")
            # Pass the text content to your handle_speech function
            # The text_content property is a string, matching your handle_speech logic
            handle_speech(event.item.text_content)
   
    
    def handle_speech(data):
        """Handle speech data regardless of format"""
        global report_text, is_dictating, current_section
        
        # Extract text from different possible formats
        if isinstance(data, str):
            transcription = data
        elif isinstance(data, llm.ChatMessage):
            if isinstance(data.content, str):
                transcription = data.content
            elif isinstance(data.content, list):
                transcription = " ".join([
                    item.text if hasattr(item, 'text') else str(item) 
                    for item in data.content
                ])
            else:
                transcription = str(data.content)
        else:
            transcription = str(data)
        
        user_text = transcription.lower().strip()
        logger.info(f"👤 User said: {transcription}")
        
        # Send transcription to web
        asyncio.create_task(send_to_client({
            "type": "transcription",
            "text": transcription
        }))

        # Check for commands
        if  assistant_fnc.has_car():
            handle_query(data)
        else:
            find_profile(data)

    def find_profile(msg: llm.ChatMessage):
        """When we don't have a car yet, prompt to look up VIN"""
        asyncio.create_task(
            session.generate_reply(instructions=LOOKUP_VIN_MESSAGE(msg))
        )
        
    def handle_query(msg: llm.ChatMessage):
        """When we have a car, handle normal queries"""
        # The session will automatically handle the user's message
        # Just trigger a reply generation
        asyncio.create_task(
            session.generate_reply()
        )

    # Agent speech handler
    @session.on("agent_speech_committed")
    def on_agent_speech(msg: llm.ChatMessage):
        if isinstance(msg.content, str):
            content = msg.content
        elif isinstance(msg.content, list):
            content = " ".join([
                item.text for item in msg.content 
                if hasattr(item, 'text')
            ])
        else:
            content = str(msg.content)
        
        logger.info(f"🤖 Agent said: {content}")
        
        # Send agent response to web client
        asyncio.create_task(send_to_client({
            "type": "agent_response",
            "text": content
        }))
    
    # Start the session
    await session.start(agent=agent, room=ctx.room,
                        room_input_options=RoomInputOptions(
                            noise_cancellation=noise_cancellation.BVC(),),
                        )
    
    
    # Greet the user
    await session.generate_reply(instructions=WELCOME_MESSAGE)
    
    # Small delay to ensure audio pipeline is ready
    await asyncio.sleep(0.5)
    logger.info("🎤 call center Agent is ready!")
    
    
    # Keep the agent running
    await asyncio.sleep(float('inf'))


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
