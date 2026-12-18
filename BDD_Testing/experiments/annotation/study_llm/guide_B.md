# Annotator guide - BDD step smells

You are one of two independent annotators. Label every step in steps.csv.

## Rules
- Work alone. Read ONLY this guide, definitions.md and steps.csv. Do not open any
  other file in the project (source code, results, reports, spreadsheets) and do
  not run any program: your independent judgement is what is being measured.
- Judge each step as written. Mark a smell only when a careful reviewer would
  agree it makes the step harder to read, trust or maintain. Judge the MEANING,
  not the presence of a keyword: "Check if the cart is empty" is a check, not a
  conditional; a word inside a quoted test value is data, not wording.
- A step can have several smells, or none.
- Use the Scenario and File columns as context only.

## Output - write labels_B.csv
CSV with header `id,codes,impl,notes`, one row per step id, all 400 ids:
- codes: smell codes separated by ';' (e.g. `S01;S23`), or `none`.
- impl: for rows whose Python implementations are listed below, the exact text of
  the implementation this step should run, or `(no implementation)` if none fits. For all
  other rows write `n/a`.
- notes: optional, short; quote the field if it contains a comma.

## Implementations (only for steps from these repositories)
### BDD_Testing (fixture corpus)
- Add <a> and <b> to get <result>
- Add <item> and the cart will now contain <itemCount> item(s)
- Add item <item> to the cart.
- Cart now contains <itemCount> number of items
- Check if the user <name> is logged in
- Checkout
- Checkout now
- Clear previous login
- Give an option to Log In
- Give an option to Log Out
- Go to active admin store
- Go to the store website
- Log in with customer name <name> and <password>
- Log out
- Log out the customer
- Login as name <name> and <password>
- Multiply <a> and <b> to get <result>
- Place order for <item>. The cart should now contain <itemcount> items
- See items available for purchase.
- Show a message <message> <linkText>
- Show the log in status for user <name>
- Sign up a new customer with name <name> email <email> and <password>
- Sign up as <name> with email <email> and <password>
- Subtract <b> from <a> to get <result>
- The vowels in English are <vowels>
- The word <word> has <count> vowels

### python-selenium-master
- Add <item> and the cart will now contain <itemCount> item(s)
- Add item <item> to the cart.
- Cart now contains <itemCount> number of items
- Check if the user <name> is logged in
- Checkout
- Checkout now
- Clear previous login
- Give an option to Log In
- Give an option to Log Out
- Go to active admin store
- Go to the store website
- Log in with customer name <name> and <password>
- Log out
- Log out the customer
- Login as name <name> and <password>
- Place order for <item>. The cart should now contain <itemcount> items
- See items available for purchase.
- Show a message <message> <linkText>
- Show the log in status for user <name>
- Sign up a new customer with name <name> email <email> and <password>
- Sign up as <customer> with email <email> and <password>
