# eGarage — User manual

## Introduction
The eGarage Service Platform connects vehicle owners with garages and service providers. It supports booking, service progress, test payments, digital invoices, feedback and support. This installation is an academic demonstration; payment gateway is in Test Mode, so do not enter genuine card/UPI credentials or sensitive personal information. A browser with network access, JavaScript and cookies is required. Maps and Razorpay use external services.

## Customer
| Task | Instructions |
|---|---|
| Register/login | Open the website, choose Register as Customer, enter fictional demo details and a strong password. Log in using your account. |
| Profile | Dashboard or Account → My Profile. Update permitted details and save. |
| Vehicles | My Activity/My Vehicles → Add Vehicle. Select vehicle type, brand, model, registration number, year and fuel type as appropriate. Use demo numbers. Edit/deactivate only your own vehicles. |
| Find services | Services → choose city/location, vehicle type, category, price range, rating/popularity/proximity sorting. Enable browser geolocation only when desired. |
| Book | View Service Details → Book Now → date → check available slots → choose compatible active vehicle and slot → Confirm Booking. Save reference. |
| Manage bookings | My Bookings → View Booking. Cancel only when permitted, track confirmed/ongoing/completed service. |
| Chat | Open your booking and its chat/tracking link; communicate with assigned garage. |
| Pay | After completion, open Payment & Invoice → Pay Now. Use documented Razorpay test methods only. Check status if checkout closes or fails. Do not repeatedly submit or pay an already-paid booking. |
| Invoice | Once payment is verified/captured, download your PDF invoice; find payments in payment history. Test invoice is not a GST tax invoice. |
| Review | Completed booking → Write a Review → 1–5 stars and comment. Edit visible own review in My Reviews; deletion/moderation follows policy. |
| Support | Support → Create Ticket. Choose your booking if relevant, category, subject and description. Open ticket to reply and see assignment, priority, history and resolution. |
| Notifications | Account/Notifications → view and mark messages as read. |
| Logout | Use Logout. Do not share account credentials. |

## Service provider
| Task | Instructions |
|---|---|
| Register/login | Choose Service Provider at registration; use demo details and strong password. |
| Profile | Account → My Profile. |
| Garage | Manage → My Garages → Register Garage. Enter name, address, city, public image and map location; submit for Admin approval. Read rejection reasons and correct/resubmit if available. |
| Services | Manage → My Services → add/edit listing for approved active garage; set category, compatible vehicle type, price, duration and image. Activate/deactivate according to availability. |
| Appointment slots | Manage → Time Slots; create non-conflicting future availability. |
| Appointments | Manage → Appointments; view assigned bookings, follow allowed status workflow, update progress and complete only after service. |
| Chat | Open assigned booking and communicate with the customer. |
| Payments | Payments; view own garage payments and invoice information as authorized. |
| Reviews | Reviews → Respond to Review; enter respectful public reply. |
| Support | Account → Support; create tickets for your own bookings or general issues. |
| Logout | Sign out when finished. |

## Administrator
Use an authorized Admin account with required Django permissions. Keep superuser credentials for trusted administrators only.
| Task | Instructions |
|---|---|
| Dashboard | View customer/provider/garage totals, booking trends, verified test collections, top services, reviews and support metrics. |
| Users | Manage → User Management; search/filter customers and providers. Activate/deactivate with reason, subject to active booking/garage restrictions. |
| Garage approval | Manage → Garage Approvals. Inspect application, approve or reject with reason. |
| Categories | Manage → Categories; create/update available service categories. |
| Bookings | Bookings; monitor platform appointments and status. |
| Transactions | Transactions and Gateway Transactions; inspect captured/test payment evidence. Never manually set payment success. |
| Review moderation | Manage → Review Moderation; hide inappropriate feedback or restore it. Negative rating alone is not grounds for removal. |
| Support | Manage → Support & Disputes; assign an admin, set priority, change Open → Under Review → Resolved → Closed, enter remarks, exchange replies. A resolution does not automatically issue a refund. |
| Reports | Choose start and end dates; export CSV or PDF. Payment figures are test collections, not actual revenue. |
| Logout | Use Logout on a trusted device. |

## Troubleshooting
- No available slot: choose a date with provider-created availability.
- Vehicle dropdown empty: add an active vehicle compatible with service type.
- Payment not completed: check payment status; only retry unpaid orders using test details; ask Admin to reconcile if gateway and app disagree.
- Login/403: check role, account active status and permissions. Do not attempt to bypass restrictions.
- Chat or live updates not working: report network/connection issue; reload only after checking booking status.
- Private support tickets and invoices must not be accessible to other accounts. Report unauthorized visibility immediately.

Menu labels can vary slightly with prior local customizations. Actual hosted URL and test account credentials are supplied privately by the project operator, not in this manual.
