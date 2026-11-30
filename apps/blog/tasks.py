"""Background email tasks for the blog application."""

from celery import shared_task
from django.core.mail import send_mail

from apps.blog.models import Comment


@shared_task
def send_new_comment_email(comment_id: int) -> None:
    """Email the post author when another user comments on their post."""
    try:
        comment = Comment.objects.select_related("post", "post__author", "author").get(
            pk=comment_id
        )
    except Comment.DoesNotExist:
        return

    if comment.author_id == comment.post.author_id:
        return

    author_name = " ".join(
        part for part in (comment.author.first_name, comment.author.last_name) if part
    )
    send_mail(
        subject=f'New comment on "{comment.post.title}"',
        message=f"{author_name}\n\n{comment.body}",
        from_email=None,
        recipient_list=[comment.post.author.email],
    )
