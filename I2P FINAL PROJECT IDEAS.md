**Date: October 24 2026**

1. Final Project Idea change  
   Following feedback from the TA on our initial idea proposal, we decided to pivot to another concept: NTHU Canteen Food ordering App  
2. Application Concepts   
   Application name: OrderUp  
   Core features:   
- Role-based (Outlet food Vendors or customer) User authentication  
- Selection of the canteens in NTHU  
- A list of each canteen’s menu and food variety  
- Allow customers to order food from the app without having to be there in person  
- Real time update of the food stock (if something runs out, it must be notified)  
- Display receipt as proof of order  
- Give option to pay cash or cashless  
- Real time status & notifications of order status\*  
- Order history and total spending  
- EN/CN language support

	User Scope:

- Customers (NTHU Students & faculty members)  
- Outlet food Vendors: Order / queue management  
- App Developers: Monitor Server loads, traffic, and security

3. How we build the app  
   Despite the shift of concept, our core foundation and technology used for the app remains almost Identical.

| Layer | Recommended Tech  | Language  | Role  |
| :---: | :---: | :---: | :---: |
| Backend /  API  | FastAPI / Django REST Framework  | Python  | Core app logic, user profiles, menu listings  |
| Database  | SQLite or (PostgreSQL \+ Redis)  | SQL | Persistent storage for user credentials, menus, and transactions |
| Frontend  | React Native (Mobile) or React (Web) or Vue+vite (easier for beginners) | JavaScript / TypeScript  | Interactive mobile screens & UI for customers/vendors  |

To make sure that our app still uses at least 50% python. We plan to make Python handle the user authentication(password hashing), menu listing management, search/filtering engine and payment(with APIs). 

Next steps: (to do before Oct 30 Meeting)

1. Create a shared Github Repo for our project, for version control and backup  
2. Define roles (Frontend lead, Backend lead, and Integration lead)  
3. Install core packages to every member’s computer  
4. Define initial Database elements (tables, databases, etc.)  
5. Discuss with the TAs either by email or TA time to get their opinion.  
6. Add 團購 function

PS. We also wish to meet up with you, or at least make a line group with you to discuss this at a more efficient rate.