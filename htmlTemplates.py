# htmlTemplates.py

css = """
<style>
.chat-container {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 20px;
}

.chat-message {
    display: flex;
    align-items: flex-start;
    padding: 10px;
    border-radius: 12px;
    max-width: 75%;
    word-wrap: break-word;
    font-family: 'Segoe UI', sans-serif;
}

.chat-message.user {
    background-color: #DCF8C6;
    align-self: flex-end;
    margin-left: auto;
    border-bottom-right-radius: 2px;
}

.chat-message.bot {
    background-color: #F1F0F0;
    align-self: flex-start;
    border-bottom-left-radius: 2px;
}

.avatar {
    width: 40px;
    height: 40px;
    border-radius: 50%;
    margin-right: 10px;
}

.message {
    flex: 1;
    font-size: 15px;
    color: #000;
}

.chat-message.user .avatar {
    margin-left: 10px;
    margin-right: 0;
}

.chat-message.user .message {
    text-align: right;
}
</style>
"""

bot_template = """
<div class="chat-message bot">
    <img class="avatar" src="https://cdn-icons-png.flaticon.com/512/4712/4712109.png">
    <div class="message">{{MSG}}</div>
</div>
"""

user_template = """
<div class="chat-message user">
    <div class="message">{{MSG}}</div>
    <img class="avatar" src="https://cdn-icons-png.flaticon.com/512/847/847969.png">
</div>
"""