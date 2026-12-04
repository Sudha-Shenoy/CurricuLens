import pymupdf

def create_btech_syllabus(filename="test_data/btech_cse_anna_univ_r2021.pdf"):
    doc = pymupdf.open()
    
    # Page 1: Anna Univ CS8501
    p1 = doc.new_page(width=612, height=792)
    text1 = """ANNA UNIVERSITY, CHENNAI
College of Engineering, Guindy
Department of Computer Science & Engineering
Bachelor of Technology (B.Tech) in Computer Science & Engineering
Regulation 2021 | Academic Year: 2024-2025 | Semester V
----------------------------------------------------------------------------------------------------
CS8501: THEORY OF COMPUTATION
Course Code: CS8501        Credits: 3        Hours/Week: 3:0:0
CIE Marks: 40             SEE Marks: 60     Total Marks: 100
Examination type: Theory

Course Objectives:
1. To understand the language hierarchy and finite automata.
2. To study regular expressions, pumping lemma, and context-free grammars.
3. To design pushdown automata and equivalence with context-free languages.
4. To introduce Turing machines and undecidability concepts.

Unit I: Finite Automata and Regular Expressions
Deterministic Finite Automata (DFA), Nondeterministic Finite Automata (NFA), Regular Expressions,
Equivalence of DFA and NFA, Minimization of DFA, Pumping Lemma for Regular Languages.

Unit II: Context Free Grammars and Pushdown Automata
Context-Free Grammars, Derivation Trees, Ambiguity in CFG, Chomsky Normal Form, Greibach Normal Form,
Pushdown Automata, Equivalence of PDA and CFG, Deterministic Pushdown Automata.

Unit III: Turing Machines and Computability
The Turing Machine Model, Programming Techniques for Turing Machines, Multi-tape Turing Machines,
Non-deterministic Turing Machines, Universal Turing Machine, Church-Turing Thesis.

Unit IV: Decidability and Undecidability
Decidable Languages, Halting Problem, Reducibility, Post Correspondence Problem (PCP),
Rice's Theorem, Decidability of Equivalence Problems for Regular Languages.

Unit V: Computational Complexity Classes
Time Complexity, Class P and Class NP, NP-Completeness, Cook-Levin Theorem,
Polynomial Time Reductions, Satisfiability Problem, Vertex Cover and Hamiltonian Cycle.

Course Outcomes:
CO1: Construct finite state machines and regular expressions for formal patterns.
CO2: Design context-free grammars and pushdown automata for structural languages.
CO3: Develop Turing machine specifications for computational algorithmic problems.
CO4: Analyze problems for decidability and computational complexity bounds.
CO5: Classify decision problems into complexity classes P, NP, and NP-Complete.

Textbooks:
1. John E. Hopcroft, Rajeev Motwani, Jeffrey D. Ullman, Introduction to Automata Theory, Pearson, 2014.
2. Michael Sipser, Introduction to the Theory of Computation, Cengage Learning, 2013.
"""
    p1.insert_text(pymupdf.Point(50, 50), text1, fontsize=10, fontname="helv")

    # Page 2: CS8591
    p2 = doc.new_page(width=612, height=792)
    text2 = """CS8591: COMPUTER NETWORKS
Course Code: CS8591        Credits: 3        Hours/Week: 3:0:0
CIE Marks: 40             SEE Marks: 60     Total Marks: 100
Examination type: Theory

Course Objectives:
1. To master network protocol architecture and the OSI/TCP-IP reference models.
2. To analyze reliable data transport, congestion control, and routing algorithms.
3. To explore modern software defined networking and network security.

Unit I: Application Layer Protocols
Principles of Network Applications, HTTP and HTTPS, DNS, Email Protocols (SMTP, IMAP, POP3),
Socket Programming, Peer-to-Peer Networks, Content Distribution Networks.

Unit II: Transport Layer Services
Multiplexing and Demultiplexing, Connectionless Transport with UDP, Principles of Reliable Data Transfer,
TCP Connection Management, Flow Control, TCP Congestion Control Mechanisms.

Unit III: Network Layer and Routing
Forwarding and Routing, Router Architecture, IPv4 and IPv6 Addressing, Subnetting, CIDR,
Routing Algorithms (Dijkstra, Bellman-Ford), OSPF, BGP, Software Defined Networking (SDN).

Unit IV: Link Layer and Local Area Networks
Error Detection and Correction, Multiple Access Links and Protocols (CSMA/CD, CSMA/CA),
Switched Local Area Networks, Ethernet, Virtual Local Area Networks (VLANs), ARP.

Unit V: Physical Layer and Network Security
Transmission Media, Wireless Networks, Wi-Fi 802.11, Network Security Principles,
Cryptography Basics, IPSec, TLS/SSL, Firewalls, Intrusion Detection Systems.

Course Outcomes:
CO1: Explain the operational principles of application layer protocols and socket architectures.
CO2: Evaluate reliable transport protocols, connection dynamics, and congestion mitigation.
CO3: Configure IP addressing schemes and execute dynamic inter-domain routing protocols.
CO4: Design switched local area network topologies with appropriate link layer controls.
CO5: Implement robust network security protocols across distributed infrastructure.

Textbooks:
1. James F. Kurose, Keith W. Ross, Computer Networking: A Top-Down Approach, Pearson, 2021.
2. Andrew S. Tanenbaum, David J. Wetherall, Computer Networks, Prentice Hall, 2011.
"""
    p2.insert_text(pymupdf.Point(50, 50), text2, fontsize=10, fontname="helv")
    
    doc.save(filename)
    doc.close()
    print(f"Created {filename}")

def create_bca_syllabus(filename="test_data/bca_mumbai_univ_cbcs_2024.pdf"):
    doc = pymupdf.open()
    p1 = doc.new_page(width=612, height=792)
    text = """UNIVERSITY OF MUMBAI
Department of Computer Applications
Bachelor of Computer Applications (BCA)
CBCS Scheme 2024 | Academic Year: 2024-2025 | Semester III
----------------------------------------------------------------------------------------------------
BCA-301: PYTHON PROGRAMMING
Subject Code: BCA-301        Credits: 4        Hours/Week: 4:0:0
CIE Marks: 25             SEE Marks: 75     Total Marks: 100
Examination type: Theory

Unit 1: Fundamentals of Python
Python Interpreter, Syntax, Variables, Data Types, Operators, Flow Control (if-else, loops),
Functions, Scope, Recursion, Lambda Expressions, String Manipulation, Modules and Packages.

Unit 2: Data Structures and Object-Oriented Programming
Lists, Tuples, Dictionaries, Sets, Comprehensions, Classes and Objects, Constructors,
Inheritance, Polymorphism, Encapsulation, Exception Handling, File I/O Operations.

Unit 3: Web Application Development with Python
Introduction to Web Frameworks, Flask Microframework, Routing, Request and Response Objects,
Templates with Jinja2, Form Handling, SQLite Integration with SQLAlchemy, Django Framework Overview.

Unit 4: Data Manipulation and Scientific Libraries
NumPy Arrays and Numerical Computation, Pandas Series and DataFrames, Data Cleaning and Filtering,
Data Aggregation, Data Visualization with Matplotlib and Seaborn, Exporting Datasets.

Course Outcomes:
CO1: Write algorithmic Python scripts using modular procedural programming constructs.
CO2: Implement object-oriented programming hierarchies and custom exception handlers.
CO3: Develop responsive database-backed web applications using Python web frameworks.
CO4: Process and visualize tabular numerical datasets using scientific data libraries.

Textbooks:
1. Mark Lutz, Learning Python, O'Reilly Media, 5th Edition, 2013.
2. Wes McKinney, Python for Data Analysis, O'Reilly Media, 2nd Edition, 2017.
"""
    p1.insert_text(pymupdf.Point(50, 50), text, fontsize=10, fontname="helv")
    doc.save(filename)
    doc.close()
    print(f"Created {filename}")

if __name__ == "__main__":
    create_btech_syllabus()
    create_bca_syllabus()
