from django import forms

MAX_PAGE_BYTES = 5 * 1024 * 1024


class MultipleFiles(forms.FileField):
    class Widget(forms.ClearableFileInput):
        allow_multiple_selected = True

    widget = Widget

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        cleaned = [super(MultipleFiles, self).clean(f, initial) for f in files]
        if len(cleaned) > 20:
            raise forms.ValidationError("Choose at most 20 files at a time.")
        for f in cleaned:
            if f.size > MAX_PAGE_BYTES:
                raise forms.ValidationError(f"{f.name} is larger than 5 MB.")
        return cleaned


class UploadForm(forms.Form):
    search = forms.CharField(label="Search name", max_length=80,
                             help_text="For example: Java developer, Tunis")
    pages = MultipleFiles(label="Saved pages (.html)",
                          widget=MultipleFiles.Widget(attrs={"accept": ".html,.htm", "multiple": True}))

    def is_valid(self):
        valid = super().is_valid()
        if not valid:
            # Put the cursor on the first field to correct, so its message is read out.
            name = next((n for n in self.errors if n in self.fields), None)
            if name:
                self.fields[name].widget.attrs["autofocus"] = True
        return valid

