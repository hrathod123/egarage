from django import forms


class ReviewForm(forms.Form):
    rating = forms.TypedChoiceField(
        choices=[(i, f'{i} star' + ('s' if i > 1 else '')) for i in range(1, 6)],
        coerce=int, widget=forms.RadioSelect, label='Your rating')
    comment = forms.CharField(max_length=1000, required=False, strip=True,
                              widget=forms.Textarea(attrs={'rows': 4, 'class': 'form-control',
                                                          'placeholder': 'Share your service experience'}))


class ResponseForm(forms.Form):
    response = forms.CharField(max_length=1000, strip=True,
                               widget=forms.Textarea(attrs={'rows': 4, 'class': 'form-control',
                                                           'placeholder': 'Write a professional response'}))


class ModerationForm(forms.Form):
    action = forms.ChoiceField(choices=[('hide', 'Hide'), ('restore', 'Restore')])
