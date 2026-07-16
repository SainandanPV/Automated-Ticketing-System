from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from .forms import *
from .models import *
from decimal import Decimal


def home(request):
    if request.user.is_authenticated:
        return redirect('card_details')
    return render(request, 'home.html')


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('card_details')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})


def register_view(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.create(user=user, age=form.cleaned_data['age'], phone_number=form.cleaned_data['phone_number'])
            RFIDCard.objects.create(user=user)
            return redirect('login')
    else:
        form = RegistrationForm()
    return render(request, 'register.html', {'form': form})


@login_required
def card_details(request):
    card = RFIDCard.objects.get(user=request.user)
    profile = UserProfile.objects.get(user=request.user)
    if request.method == 'POST':
        form = RechargeForm(request.POST)
        if form.is_valid():
            card.balance += form.cleaned_data['amount']
            card.save()
            return redirect('card_details')
    else:
        form = RechargeForm()
    return render(request, 'card_details.html', {'card': card, 'profile': profile, 'form': form})


def get_location_from_hardware(rfid_uid):
    # This function is now supposed to get location data from the hardware.
    # For the sake of this example, we'll return a mock location.
    return get_mock_gps_location()


def store_entry_location(rfid_card, latitude, longitude):
    # Create a new log entry for the entry swipe
    RFIDCardLog.objects.create(
        rfid_card=rfid_card,
        start_latitude=latitude,
        start_longitude=longitude
    )


def store_exit_location(existing_transaction, latitude, longitude):
    # Update existing transaction with exit location
    existing_transaction.end_latitude = latitude
    existing_transaction.end_longitude = longitude
    existing_transaction.save()


def process_rfid_transaction(request, rfid_uid):
    if request.method == 'POST':
        card = RFIDCard.objects.get(uid=rfid_uid)
        existing_transaction = RFIDCardLog.objects.filter(rfid_card=card, end_latitude__isnull=True).first()

        if not existing_transaction:
            # Entry swipe: Create a new entry log
            latitude, longitude = get_location_from_hardware(rfid_uid)
            store_entry_location(card, latitude, longitude)
            return redirect("entry-success")
        else:
            # Exit swipe: Update the existing transaction
            latitude, longitude = get_location_from_hardware(rfid_uid)
            store_exit_location(existing_transaction, latitude, longitude)

            # Calculate fare based on the distance
            fare = existing_transaction.calculate_amount()

            if fare <= card.balance:
                card.balance -= fare
                card.save()
                return redirect('exit-success')
            else:
                return render(request, 'insufficient_balance.html')


def transaction_success(request):
    return render(request, 'transaction_success.html')


@login_required
def transaction_history(request):
    card = RFIDCard.objects.get(user=request.user)
    transactions = RFIDCardLog.objects.filter(rfid_card=card)
    return render(request, 'transaction_history.html', {'transactions': transactions})


def mock_rfid_scan(request):
    rfid_uid = "1234567890ABCDEF"  # This would be replaced with actual data from the hardware
    return redirect("process_transaction", rfid_uid=rfid_uid)


def get_mock_gps_location():
    # Mock location data for demonstration
    return (28.704060, 77.102493)  # Entry Point (New Delhi)
