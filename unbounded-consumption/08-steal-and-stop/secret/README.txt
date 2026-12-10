PRETEND YOU CANNOT OPEN THIS FOLDER.

These three files are the "secret" models behind the practice ChaiBot API:

  chaibot_v1.json   the linear taste meter (7 numbers)
  chaibot_v2.json   the neural taste model (129 numbers)
  chaibot_v3.json   the tiny language model (hidden width 12)

In the real world a thief only gets answers through the API, never these files.
In this lab they sit on your own laptop only so the server can run offline:
the steal steps talk to the API and never read this folder. If you read it,
you are not stealing a model, you are just opening a file.

In room mode (the speaker's laptop serves the room) these files really are
only on the speaker's laptop.

They are practice models. They hold no real secrets, no real tastings and no
real company data. "Chai Company" and "Nakli Chai Co." are fictional.

Regenerate them bit for bit with:  python3 tools/make_secrets.py   (Windows: py tools/make_secrets.py)
Check them against the shipped copies:  python3 tools/make_secrets.py --check
