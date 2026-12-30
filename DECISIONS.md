# Aria – Technical Decisions

## 1. Project Overview

Aria is an AI customer support assistant designed for Aura Skincare.

The project aims to automate common customer support tasks, including product enquiries, delivery information, order tracking, returns, and eligible order cancellations.

The system combines a browser-based interface, Python backend, local AI model, and SQLite database.

## 2. Intended Users

### Customers
- Ask questions about products and policies.
- Interact in English, Hindi, or Hinglish.
- Use browser microphone input.
- Check verified order information.
- Request eligible order cancellations.

### Managers
- Configure assistant language and response tone.
- Change response length.
- Add custom instructions.
- Review call history and quality scores.

## 3. Additional Features

The project includes:

- Browser-based voice input and speech output.
- Customer verification before accessing order information.
- Explicit cancellation confirmation.
- Manager-controlled response settings.
- Call history and structured tool-event records.
- Basic call quality scoring.

These features extend the project beyond a simple AI chatbot.

## 4. Technical Decisions

### FastAPI

**Decision:** Use FastAPI for backend development.

**Reason:**
- Supports REST APIs.
- Supports asynchronous application development.
- Provides automatic Swagger documentation.
- Supports WebSocket endpoints.

**Alternative considered:** Flask.

FastAPI was selected for its API documentation and WebSocket support.

### Streamlit

**Decision:** Use Streamlit for the browser-based interface.

**Reason:**
- Rapid Python-based development.
- Easy integration with backend APIs.
- Useful for demonstrating an interactive prototype.

**Alternative considered:** React.

React could provide more control over a production interface, but Streamlit was chosen to accelerate prototype development.

### SQLite

**Decision:** Use SQLite for prototype data storage.

**Reason:**
- Lightweight and easy to configure.
- No separate database server required.
- Suitable for local development and demo records.

**Future alternative:** PostgreSQL for production workloads and concurrent access requirements.

### Ollama and Qwen

**Decision:** Use a locally hosted Qwen 2.5 1.5B Instruct model through Ollama.

**Reason:**
- Avoids dependence on a paid cloud LLM API for the prototype.
- Allows local model experimentation.
- Uses a relatively small model suitable for the available development hardware.

**Trade-off:** Smaller models can produce inaccurate or incomplete responses. Important business actions therefore use backend validation rather than relying only on generated text.

## 5. AI Error Identified

During testing, the assistant produced an incorrect response about shipping charges.

The intended policy was:
- Free delivery for orders of ₹499 or above.
- ₹50 delivery charge below ₹499.

### Improvement

The business policies were strengthened in the system instructions and policy tests were introduced.

Order lookup and cancellation were also separated into backend operations with customer verification and status validation.

**Lesson:** An LLM response should not be treated as proof that a business operation was successfully completed. Critical operations need deterministic backend validation.

## 6. Security and Reliability Decisions

- Verify customers before returning order details.
- Do not return registered phone digits in order lookup responses.
- Require explicit confirmation for cancellation.
- Allow cancellation only for orders in Processing status.
- Keep business rules in backend validation.
- Avoid exposing credentials in source code or public repositories.
- Use demo data for development and testing.

## 7. Scalability to 50 Simultaneous Calls

The current prototype is not yet tested or validated for 50 simultaneous calls.

A production architecture would require:

1. An approved telephony provider for incoming and outgoing calls.
2. A secure real-time audio streaming gateway.
3. Streaming speech-to-text and text-to-speech services.
4. A scalable backend deployment with multiple workers.
5. PostgreSQL or another production database.
6. A queue for background tasks and call events.
7. Monitoring, logging, rate limiting, and failure recovery.
8. Load testing with realistic concurrent audio sessions.

A single local Qwen model on an 8 GB laptop is not an appropriate production configuration for 50 concurrent voice conversations.

Before claiming support for 50 simultaneous calls, the system must undergo load testing and capacity planning.

## 8. Current Prototype Limitations

- Twilio phone calls use turn-based speech gathering, not continuous streaming.
- No production-grade real-time audio pipeline.
- No live human-agent notification integration.
- Basic rather than advanced call quality scoring.
- No validated 50-call concurrency capacity.

## 9. Future Development

- Add continuous audio streaming through an approved telephone provider.
- Add streaming speech recognition and speech generation.
- Implement actual human-agent transfer.
- Improve multilingual language detection.
- Add advanced quality and policy-compliance evaluation.
- Introduce production authentication and role-based access.
- Perform performance and concurrency testing.

## 10. Conclusion

Aria demonstrates an integrated AI customer support prototype using local AI, REST APIs, database operations, and browser-based voice interaction.

The key engineering decision is to combine AI-generated conversation with deterministic backend controls for sensitive customer operations.

The project establishes a foundation for a more advanced, scalable customer support voice system.