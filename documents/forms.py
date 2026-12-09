
from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm

from .models import Document, DocumentShare
from .validators import validate_document_file


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "password1",
            "password2",
        ]

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]

        if commit:
            user.save()

        return user


class DocumentUploadForm(forms.ModelForm):

    class Meta:
        model = Document
        fields = ["title", "file"]

    def clean_title(self):
        title = self.cleaned_data["title"]

        if not title or not title.strip():
            raise forms.ValidationError(
                "Document title is required."
            )

        return title.strip()

    def clean_file(self):
        uploaded_file = self.cleaned_data["file"]
        return validate_document_file(uploaded_file)


class DocumentShareForm(forms.ModelForm):

    username = forms.CharField(max_length=150)

    class Meta:
        model = DocumentShare
        fields = ["permission"]

    def clean_username(self):
        username = self.cleaned_data["username"]

        try:
            self.target_user = User.objects.get(
                username=username
            )
        except User.DoesNotExist:
            raise forms.ValidationError(
                "User does not exist."
            )

        return username
