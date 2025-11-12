def get_email_body(msg):
    """
    Extracts the text/html body from an email message.
    Falls back to text/plain if HTML is not available.
    """
    html_body = None
    plain_body = None
    
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition"))

            if "attachment" not in content_disposition:
                if content_type == "text/html":
                    html_body = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', 'ignore')
                elif content_type == "text/plain":
                    plain_body = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', 'ignore')
    else:
        content_type = msg.get_content_type()
        if content_type == "text/html":
             html_body = msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8', 'ignore')
        elif content_type == "text/plain":
             plain_body = msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8', 'ignore')

    return html_body or plain_body
