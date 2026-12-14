# Decisions — SAT Telegram bot

## Decisions made
- Used full subscription check with bot instance (is_subscribed_to_all with cache)
- Implemented 3-type captcha (math, emoji, text) for better security
- Used real-time analytics dashboard with comprehensive statistics
- Implemented advanced user search with multiple filters (query, points, verification, ban status, dates)
- Premium emoji integration uses fallback mechanism for compatibility
- Menu overrides stored as JSON in settings table for flexibility
- Admin CRUD uses FSM states for multi-step input collection
- Broadcast system sends to all users with basic error handling
- Owner editor windows use unified handler with window-specific content functions
- Database schema includes all necessary tables for overrides and history
- ScreenManager used for clean chat (delete old screens before showing new)
- Security: input validation on all user inputs, proper error handling, no hardcoded secrets
- Elegance: consistent UI formatting, proper HTML escaping, fallback mechanisms
