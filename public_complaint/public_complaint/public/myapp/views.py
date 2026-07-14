from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.contrib import messages
from .models import *
# Create your views here.

def index(request):
    return render(request, "index.html")


def register_public(request):
    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        # Prevent duplicate username
        if Login.objects.filter(username=username).exists():
            messages.error(request, "Username already taken")
            return redirect("/register")

        try:
            login_obj = Login.objects.create_user(
                username=username,
                password=password,
                userType="citizen",
                viewPass=password
            )
        except:
            messages.error(request, "Error creating account. Try again.")
            return redirect("/register")

        # Create Citizen profile
        Citizen.objects.create(
            loginid=login_obj,
            name=request.POST.get("name"),
            email=request.POST.get("email"),
            phone=request.POST.get("phone"),
            address=request.POST.get("address"),
        )

        messages.success(request, "Registration successful. Please login.")
        return redirect("/login")

    return render(request, "user_register.html")

def register_staff(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        dept_id = request.POST.get("department")

        if Login.objects.filter(username=username).exists():
            messages.error(request, "Username already taken")
            return redirect("/register_staff")

        login_obj = Login.objects.create_user(
            username=username,
            password=password,
            userType="staff",
            viewPass=password
        )

        department = Department.objects.get(id=dept_id)

        Staff.objects.create(
            loginid=login_obj,
            name=request.POST.get("name"),
            department=department,
            phone=request.POST.get("phone"),
            email=request.POST.get("email"),
            profile_pic=request.FILES.get("profile_pic"),
            status="pending"
        )

        messages.success(request, "Staff registered successfully.")
        return redirect("/login")

    departments = Department.objects.all()
    return render(request, "staff_register.html", {
        "departments": departments
    })


def login_view(request):
    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(username=username, password=password)

        if not user:
            messages.error(request, "Invalid username or password")
            return redirect("/login")

        # ================= ADMIN LOGIN =================
        if user.userType == "admin":
            login(request, user)
            request.session["aid"] = user.id
            return redirect("/admin_home")

        # ================= STAFF LOGIN =================
        if user.userType == "staff":
            try:
                staff = Staff.objects.get(loginid=user)
                if staff.status == "blocked":
                    messages.error(request, "Your account has been blocked. Please contact admin.")
                    return redirect("/login")
                if staff.status != "active":
                    messages.error(request, "Staff account not approved yet")
                    return redirect("/login")
            except Staff.DoesNotExist:
                messages.error(request, "Staff profile not found")
                return redirect("/login")

            login(request, user)
            request.session["sid"] = user.id
            return redirect("/staff_home")

        # ================= CITIZEN LOGIN =================
        if user.userType == "citizen":
            try:
                Citizen.objects.get(loginid=user)
            except Citizen.DoesNotExist:
                messages.error(request, "Citizen profile not found")
                return redirect("/login")

            login(request, user)
            request.session["cid"] = user.id
            return redirect("/citizen_home")

        # ================= INVALID USER =================
        messages.error(request, "Invalid account type")
        return redirect("/login")

    return render(request, "login.html")

def logout_view(request):
    logout(request)
    if 'cid' in request.session:
        del request.session['cid']
    if 'sid' in request.session:
        del request.session['sid']
    if 'aid' in request.session:
        del request.session['aid']
    request.session.flush()
    return redirect("/login")

@never_cache
def admin_home(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    return render(request, "ADMIN/index.html")

def admin_view_users(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    users = Citizen.objects.all()
    return render(request, "ADMIN/view_users.html", {"users": users})

def admin_view_staff(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    staff_list = Staff.objects.all()
    return render(request, "ADMIN/view_staff.html", {"staff": staff_list})


def approve_staff(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    staff_id = request.GET.get("id")

    try:
        staff = Staff.objects.get(id=staff_id)
        staff.status = "active"
        staff.save()
        messages.success(request, "Staff approved successfully")
    except:
        messages.error(request, "Staff not found")

    return redirect("/view_staff")

def block_staff(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    staff_id = request.GET.get("id")
    try:
        staff = Staff.objects.get(id=staff_id)
        staff.status = "blocked"
        staff.save()
        messages.success(request, "Staff blocked successfully")
    except:
        messages.error(request, "Staff not found")
    return redirect("/view_staff")

def unblock_staff(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    staff_id = request.GET.get("id")
    try:
        staff = Staff.objects.get(id=staff_id)
        staff.status = "active"
        staff.save()
        messages.success(request, "Staff unblocked successfully")
    except:
        messages.error(request, "Staff not found")
    return redirect("/view_staff")

def admin_view_complaints(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    complaints = Complaint.objects.all().order_by('-created_at')
    complaint_data = []

    for c in complaints:
        latest_action = ComplaintAction.objects.filter(complaint=c).order_by('-action_date').first()
        complaint_data.append({
            "complaint": c,
            "latest_action": latest_action
        })

    return render(request, "ADMIN/view_complaints.html", {"complaint_data": complaint_data})

def admin_assign_staff(request):
    if 'aid' not in request.session:
        return redirect('/login/')
        
    complaint_id = request.GET.get('id')
    if not complaint_id:
        return redirect('/admin_view_complaints/')
        
    try:
        complaint = Complaint.objects.get(id=complaint_id)
    except Complaint.DoesNotExist:
        return redirect('/admin_view_complaints/')
        
    staff_list = Staff.objects.filter(department=complaint.department, status='active')
    
    if request.method == "POST":
        staff_id = request.POST.get("staff_id")
        try:
            selected_staff = Staff.objects.get(id=staff_id)
            complaint.assigned_staff = selected_staff
            complaint.save()
            messages.success(request, f"Complaint assigned to {selected_staff.name} successfully.")
        except Staff.DoesNotExist:
            messages.error(request, "Staff not found.")
        return redirect('/admin_view_complaints/')
        
    return render(request, "ADMIN/assign_staff.html", {
        "complaint": complaint,
        "staff_list": staff_list
    })

def admin_add_department(request):
    # Admin session check
    if 'aid' not in request.session:
        return redirect('/login/')

    if request.method == "POST":
        name = request.POST.get("name")
        description = request.POST.get("description")

        if Department.objects.filter(name=name).exists():
            messages.error(request, "Department already exists.")
        else:
            Department.objects.create(
                name=name,
                description=description
            )
            messages.success(request, "Department added successfully.")

        return redirect('/admin_add_department/')

    departments = Department.objects.all().order_by('name')

    return render(request, "ADMIN/add_department.html", {
        "departments": departments
    })

def admin_view_department(request):
    # Admin session check
    if 'aid' not in request.session:
        return redirect('/login/')

    departments = Department.objects.all().order_by('name')

    return render(request, "ADMIN/view_department.html", {
        "departments": departments
    })


def admin_edit_department(request):
    if 'aid' not in request.session:
        return redirect('/login/')

    dept_id = request.GET.get('id')
    try:
        department = Department.objects.get(id=dept_id)
    except Department.DoesNotExist:
        messages.error(request, "Department not found.")
        return redirect('/admin_view_department/')

    if request.method == "POST":
        name = request.POST.get("name")
        description = request.POST.get("description")

        # Check if another department has the same name
        if Department.objects.filter(name=name).exclude(id=dept_id).exists():
            messages.error(request, "Another department with this name already exists.")
        else:
            department.name = name
            department.description = description
            department.save()
            messages.success(request, "Department updated successfully.")
            return redirect('/admin_view_department/')

    return render(request, "ADMIN/edit_department.html", {
        "department": department
    })


def admin_delete_department(request):
    if 'aid' not in request.session:
        return redirect('/login/')

    dept_id = request.GET.get('id')
    try:
        department = Department.objects.get(id=dept_id)
        department.delete()
        messages.success(request, "Department deleted successfully.")
    except Department.DoesNotExist:
        messages.error(request, "Department not found.")
    
    return redirect('/admin_view_department/')


def admin_view_feedbacks(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    feedbacks = Feedback.objects.select_related(
        'citizen', 'complaint'
    ).order_by('-created_at')

    return render(request, "ADMIN/view_feedbacks.html", {
        "feedbacks": feedbacks
    })


def admin_reply_feedback(request, feedback_id):
    if 'aid' not in request.session:
        return redirect('/login/')
    feedback = Feedback.objects.get(id=feedback_id)

    if request.method == "POST":
        reply = request.POST.get('reply')
        feedback.reply = reply
        feedback.save()
        messages.success(request, "Reply saved successfully.")
        return redirect('/admin_view_feedback/')

    return render(request, "ADMIN/reply_feedback.html", {
        "feedback": feedback
    })


def admin_delete_reply(request, feedback_id):
    if 'aid' not in request.session:
        return redirect('/login/')
    try:
        feedback = Feedback.objects.get(id=feedback_id)
        feedback.reply = None
        feedback.save()
        messages.success(request, "Reply deleted successfully.")
    except Feedback.DoesNotExist:
        messages.error(request, "Feedback not found.")
    
    return redirect('/admin_view_feedback/')


def admin_view_reports(request):
    if 'aid' not in request.session:
        return redirect('/login/')
    reports = Report.objects.select_related(
        'complaint', 'reporter'
    ).order_by('-created_at')

    return render(request, "ADMIN/view_reports.html", {
        "reports": reports
    })


def staff_home(request):
    if 'sid' not in request.session:
        return redirect('/login/')
    return render(request, "STAFF/index.html")


@never_cache
def my_profile(request):
    if 'sid' not in request.session:
        return redirect('/login/')

    try:
        staff_member = Staff.objects.get(loginid_id=request.session['sid'])
    except Staff.DoesNotExist:
        return redirect('/login/')

    if request.method == "POST":
        staff_member.name = request.POST.get("name")
        staff_member.email = request.POST.get("email")
        staff_member.phone = request.POST.get("phone")
        if request.FILES.get("profile_pic"):
            staff_member.profile_pic = request.FILES.get("profile_pic")
        staff_member.save()
        messages.success(request, "Profile updated successfully.")
        return redirect('/staff_my_profile/')

    return render(request, "STAFF/staff_profile.html", {"staff": staff_member})

def staff_complaints(request):
    # Session check
    if 'sid' not in request.session:
        return redirect('/login/')

    try:
        staff = Staff.objects.get(loginid_id=request.session['sid'])
    except Staff.DoesNotExist:
        return redirect('/login/')

    complaints = Complaint.objects.filter(
        assigned_staff=staff
    ).select_related('citizen').order_by('-created_at')

    return render(
        request,
        "STAFF/staff_complaints.html",
        {
            "staff": staff,
            "complaints": complaints
        }
    )
def add_complaint_action(request):
    if 'sid' not in request.session:
        return redirect('/login/')

    try:
        staff = Staff.objects.get(loginid_id=request.session['sid'])
    except Staff.DoesNotExist:
        return redirect('/login/')

    if request.method == "POST":
        complaint_id = request.POST.get('complaint_id')

        complaint = Complaint.objects.filter(
            id=complaint_id,
            assigned_staff=staff
        ).first()

        if not complaint:
            return redirect('/staff_complaints/')

        # Redirect to the action page with complaint_id in GET
        return redirect(f'/staff_complaint_action_page/?complaint_id={complaint.id}')
    
    return redirect('/staff_complaints/')


def staff_complaint_action_page(request):
    if 'sid' not in request.session:
        return redirect('/login/')

    try:
        staff = Staff.objects.get(loginid_id=request.session['sid'])
    except Staff.DoesNotExist:
        return redirect('/login/')

    complaint_id = request.GET.get('complaint_id')
    if not complaint_id:
        return redirect('/staff_complaints/')

    complaint = Complaint.objects.filter(
        id=complaint_id,
        assigned_staff=staff
    ).first()

    if not complaint:
        return redirect('/staff_complaints/')

    if request.method == "POST":
        ComplaintAction.objects.create(
            complaint=complaint,
            staff=staff,
            action_note=request.POST.get("action_note"),
            status_updated_to=request.POST.get("status_updated_to"),
            action_image=request.FILES.get("action_image")
        )
        complaint.status = request.POST.get("status_updated_to")
        complaint.save()
        return redirect('/staff_complaints/')

    actions = ComplaintAction.objects.filter(
        complaint=complaint
    ).select_related('staff').order_by('-action_date')

    return render(request, "STAFF/add_complaint_action.html", {
        "staff": staff,
        "complaint": complaint,
        "actions": actions
    })



@never_cache
def citizen_home(request):
    if 'cid' not in request.session:
        return redirect('/login/')
    return render(request, "CITIZEN/index.html")

@never_cache
def citizen_profile(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
    except Citizen.DoesNotExist:
        return redirect('/login/')

    if request.method == "POST":
        citizen.name = request.POST.get("name")
        citizen.email = request.POST.get("email")
        citizen.phone = request.POST.get("phone")
        citizen.address = request.POST.get("address")
        citizen.save()
        messages.success(request, "Profile updated successfully.")
        return redirect('/citizen_profile/')

    return render(request, "CITIZEN/profile.html", {"citizen": citizen})

@never_cache
def citizen_add_complaint(request):
    if 'cid' not in request.session:
        return redirect('/login')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
    except Citizen.DoesNotExist:
        return redirect('/login')

    departments = Department.objects.all()

    if request.method == "POST":
        title = request.POST.get("title")
        description = request.POST.get("description")
        
        # Get detailed location fields
        area = request.POST.get("area")
        landmark = request.POST.get("landmark")
        district = request.POST.get("district")
        pincode = request.POST.get("pincode")
        
        # Format location string
        location = f"{area}, Near {landmark}, {district}, PIN: {pincode}"
        
        department_id = request.POST.get("department")
        image = request.FILES.get("damaged_image")

        department = None
        if department_id:
            department = Department.objects.get(id=department_id)

        Complaint.objects.create(
            citizen=citizen,
            title=title,
            description=description,
            location=location,
            department=department,
            damaged_image=image
        )

        return redirect("/citizen_home")

    return render(request, "CITIZEN/add_complaint.html", {
        "departments": departments
    })

def user_view_complaints(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
    except Citizen.DoesNotExist:
        return redirect('/login/')

    complaints = Complaint.objects.filter(
        citizen=citizen
    ).order_by('-created_at')

    # For each complaint, check if feedback already exists
    for complaint in complaints:
        complaint.existing_feedback = Feedback.objects.filter(
            complaint=complaint, 
            citizen=citizen
        ).first()

    return render(request, "CITIZEN/view_complaints.html", {
        "complaints": complaints
    })

def add_feedback(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
    except Citizen.DoesNotExist:
        return redirect('/login/')

    if request.method == "POST":
        complaint_id = request.POST.get('complaint_id')
        message = request.POST.get('message')
        rating = request.POST.get('rating')

        try:
            complaint = Complaint.objects.get(
                id=complaint_id,
                citizen=citizen,
                status__in=["Completed", "Finished"]
            )
        except Complaint.DoesNotExist:
            messages.error(request, "Invalid complaint or status.")
            return redirect('/user_view_complaints/')

        # Prevent duplicate feedback via POST
        if Feedback.objects.filter(complaint=complaint, citizen=citizen).exists():
            messages.warning(request, "You have already submitted feedback for this complaint.")
            return redirect('/view_feedbacks/')

        Feedback.objects.create(
            citizen=citizen,
            complaint=complaint,
            message=message,
            rating=rating
        )
        messages.success(request, "Feedback submitted successfully.")
        return redirect('/view_feedbacks/')

    # Handle GET request
    complaint_id = request.GET.get('id')
    try:
        complaint = Complaint.objects.get(
            id=complaint_id,
            citizen=citizen,
            status__in=["Completed", "Finished"]
        )
    except Complaint.DoesNotExist:
        return redirect('/user_view_complaints/')

    # Check if feedback already exists
    if Feedback.objects.filter(complaint=complaint, citizen=citizen).exists():
        messages.warning(request, "You have already submitted feedback for this complaint. You can edit or delete it instead.")
        return redirect('/user_view_complaints/')

    return render(request, "CITIZEN/add_feedback.html", {"complaint": complaint})


def edit_feedback(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    feedback_id = request.GET.get('id')
    if not feedback_id:
        return redirect('/view_feedbacks/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
        feedback = Feedback.objects.get(id=feedback_id, citizen=citizen)
    except (Citizen.DoesNotExist, Feedback.DoesNotExist):
        return redirect('/view_feedbacks/')

    if request.method == "POST":
        message = request.POST.get('message')
        rating = request.POST.get('rating')

        feedback.message = message
        feedback.rating = rating
        feedback.save()
        messages.success(request, "Feedback updated successfully.")
        return redirect('/view_feedbacks/')

    return render(request, "CITIZEN/edit_feedback.html", {"feedback": feedback})


def delete_feedback(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    feedback_id = request.GET.get('id')
    if not feedback_id:
        return redirect('/view_feedbacks/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
        Feedback.objects.filter(id=feedback_id, citizen=citizen).delete()
        messages.success(request, "Feedback deleted successfully.")
    except:
        messages.error(request, "Error deleting feedback.")

    return redirect('/view_feedbacks/')



def view_feedbacks(request):
    # Ensure user is logged in
    if 'cid' not in request.session:
        return redirect('/login/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
    except Citizen.DoesNotExist:
        return redirect('/login/')

    # Get only feedbacks submitted by this citizen
    feedbacks = Feedback.objects.filter(citizen=citizen).select_related('complaint').order_by('-created_at')

    return render(request, "CITIZEN/view_feedbacks.html", {
        "feedbacks": feedbacks
    })



def add_report(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
    except Citizen.DoesNotExist:
        return redirect('/login/')

    complaint_id = request.GET.get('id')
    if not complaint_id:
        return redirect('/user_view_complaints/')

    try:
        complaint = Complaint.objects.get(
            id=complaint_id,
            citizen=citizen,
            status__in=["Completed", "Finished"]
        )
    except Complaint.DoesNotExist:
        return redirect('/user_view_complaints/')

    if request.method == "POST":
        subject = request.POST.get('subject')
        description = request.POST.get('description')

        Report.objects.create(
            reporter=citizen,
            complaint=complaint,
            subject=subject,
            description=description
        )
        return redirect('/view_reports/')

    return render(request, "CITIZEN/add_report.html", {
        "complaint": complaint
    })


def view_reports(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    reports = Report.objects.select_related(
        'complaint', 'reporter'
    ).order_by('-created_at')

    return render(request, "CITIZEN/view_reports.html", {
        "reports": reports
    })


def staff_complaint_detail(request):
    if 'sid' not in request.session:
        return redirect('/login/')

    complaint_id = request.GET.get('id')
    if not complaint_id:
        return redirect('/staff_complaints/')

    try:
        staff = Staff.objects.get(loginid_id=request.session['sid'])
        complaint = Complaint.objects.get(
            id=complaint_id,
            assigned_staff=staff
        )
    except (Staff.DoesNotExist, Complaint.DoesNotExist):
        return redirect('/staff_complaints/')

    actions = ComplaintAction.objects.filter(complaint=complaint).order_by('-action_date')

    return render(request, "STAFF/complaint_detail.html", {
        "complaint": complaint,
        "actions": actions,
        "staff": staff
    })


def citizen_complaint_detail(request):
    if 'cid' not in request.session:
        return redirect('/login/')

    complaint_id = request.GET.get('id')
    if not complaint_id:
        return redirect('/user_view_complaints/')

    try:
        citizen = Citizen.objects.get(loginid_id=request.session['cid'])
        complaint = Complaint.objects.get(
            id=complaint_id,
            citizen=citizen
        )
    except (Citizen.DoesNotExist, Complaint.DoesNotExist):
        return redirect('/user_view_complaints/')

    actions = ComplaintAction.objects.filter(complaint=complaint).order_by('-action_date')

    # Progress Bar Logic
    status_percentages = {
        'Pending': 10,
        'Assigned': 30,
        'In Progress': 60,
        'Completed': 100,
        'Finished': 100,
        'Rejected': 100,
    }
    progress = status_percentages.get(complaint.status, 0)

    return render(request, "CITIZEN/complaint_detail.html", {
        "complaint": complaint,
        "actions": actions,
        "progress": progress
    })


def admin_complaint_detail(request):
    if 'aid' not in request.session:
        return redirect('/login/')

    complaint_id = request.GET.get('id')
    if not complaint_id:
        return redirect('/admin_view_complaints/')

    try:
        complaint = Complaint.objects.get(id=complaint_id)
    except Complaint.DoesNotExist:
        return redirect('/admin_view_complaints/')

    actions = ComplaintAction.objects.filter(complaint=complaint).order_by('-action_date')

    return render(request, "ADMIN/complaint_detail.html", {
        "complaint": complaint,
        "actions": actions
    })
