⚙️ Setup Guide
==============

.. warning::
    I would probably prefer if you don't run an instance of my bot. And I'm honestly not a very good programmer. Nevertheless:

🤵 Requirements
###############

* Python ``3.15`` or higher;
* A ``PostgreSQL`` database;
* A bunch of various API tokens for the ``.env`` file.

🔨 Installation
###############

1. Clone the :iconify:`fa-brands:github` `repository <https://github.com/Aluerie/IrenesBot>`_ and change directory to the newly created folder:

   .. code-block:: bash

      git clone https://github.com/Aluerie/IrenesBot
      cd ./IrenesBot

2. The bot installs :iconify:`fa-brands:github` `Shared-Bot-Utilities <https://github.com/Aluerie/Shared-Bot-Utilities>`_
   from a checkout next to this repository's folder, so clone it there.
   ``make setup`` in the next step does it for you, otherwise run:

   .. code-block:: bash

      git clone https://github.com/Aluerie/Shared-Bot-Utilities.git ../Shared-Bot-Utilities

3. Create a virtual environment and install the dependencies with your preferred :iconify:`devicon:python` Python package manager.
   I prefer :iconify:`material-icon-theme:uv` `uv <https://docs.astral.sh/uv/>`_: the repository is set up for it,
   so ``uv run src/main.py`` creates the ``.venv`` and installs everything on its own if needed.
   I also made a :iconify:`material-icon-theme:makefile` Makefile with handy recipes for common chores
   (they are :iconify:`devicon:powershell` PowerShell, so it needs ``pwsh``, even on Linux).
   Run ``make`` to list them all.

   .. tab-set::
      :class: outline

      .. tab-item:: :iconify:`material-icon-theme:makefile` Makefile

         .. code-block:: bash

            make setup  # clones Shared-Bot-Utilities, installs the dependencies and pre-commit hooks

      .. tab-item:: :iconify:`material-icon-theme:uv` uv

         .. code-block:: bash

            uv sync

      .. tab-item:: :iconify:`devicon:pypi` pip

         .. code-block:: bash

            python3.15 -m venv .venv
            ./.venv/Scripts/Activate.ps1  # PowerShell on Windows
            source ./.venv/bin/activate  # Linux
            python -m pip install .

4. Copy ``.env.example`` to ``.env`` and fill out all the needed config parameters, API keys, credentials and passwords in it.
5. Replace the Twitch IDs and some other constants in ``src/utils/const.py`` with your own.
6. You don't need to create the :iconify:`griddy-icons:sql` SQL tables yourself:
   on every start, the bot applies the migrations from the ``migrations`` folder that the database doesn't have yet.
7. Run the bot with one of the following commands.
   Note that I chose to have working directory as project root folder and run the bot with ``uv run src/main.py`` over switching directory to ``src`` first.
   ``uv run src/main.py --help`` lists its CLI options.

   .. tab-set::
      :class: outline

      .. tab-item:: :iconify:`material-icon-theme:makefile` Makefile

         .. code-block:: bash

            make ride  # all components, local adapter, test account
            make run  # the same, but only the components listed in the git-ignored `devtools/subset.py`

      .. tab-item:: :iconify:`material-icon-theme:uv` uv

         .. code-block:: bash

            uv run src/main.py  # can add some CLI options

      .. tab-item:: :iconify:`devicon:python` python

         .. code-block:: bash

            python src/main.py  # can add some CLI options

.. tip::

   ``make docs-serve`` builds these docs and opens them in the browser, rebuilding them on every change,
   including changes to the commands' docstrings in ``src``.

🌊 Process Managers
###################

Personally, I run the bot in :iconify:`devicon:docker` Docker on my VPS, with Docker Compose.
You can use anything you like though, even a simple manual :iconify:`devicon:python` ``python src/main.py``.
My setup is ``Dockerfile`` and ``compose.yml`` in the repository root folder:
Docker starts the bot again whenever it exits and checks that its event loop is alive (the healthcheck),
and its logs go to the systemd journal (``journalctl -t irebot``).

.. tip::
   ``make docker`` runs the same image on your machine, with the test account and the local adapter
   (``compose.dev.yml``). It needs ``../Shared-Bot-Utilities`` next to this repository, like the rest of the setup.

.. _adapter_setup:

🔌 Adapter Setup
#################

1. Decide whether you want to use local adapter (**localhost**) or remote (personally, I'm currently using **ngrok-free.app**).
   Remote allows other people to authorize the bot permissions, but requires a web app with a public-facing URL running.
   While localhost is perfect for one-channel bots, nothing wrong with a bot serving only one channel.

   .. caution::

      In the further points I will use ``https://parrot-thankful-trivially.ngrok-free.app`` as an example for *my own convenience* - 
      replace it with your own public-facing URL if you are actually making a twitch bot of your own. 

2. `Twitch Developer Console <https://dev.twitch.tv/console>`_ with the bot application (e.g. for me at ``@Irene_Adler__`` account).
   We need to edit **OAuths Redirect URLs**:
   
   .. tab-set::

      .. tab-item:: Local

         http://localhost:4343/oauth/callback

      .. tab-item:: Ngrok

         https://parrot-thankful-trivially.ngrok-free.app/oauth/callback

   .. image:: /_static/images/twitch-dev-console.png

3. At this point, with ``local`` setup - no extra actions needed, skip to the next step.
   Ngrok, however, needs a setup:
   In your terminal run (``parrot-thankful-trivially.ngrok-free.app`` is host-name I was given so replace that with your own):

   .. code-block:: bash

      ngrok http --url=parrot-thankful-trivially.ngrok-free.app 4343

   Note that the port should be 4343, as twitchio adapter works on it as well.
   Ignore ngrok dashboard saying to use port 80, it's just an example.

   .. tip:: 

      You can setup ``ngrok service`` for the web-app server to run 24/7. 
      I have examples of ``ngrok.yml`` config file in the root folder.
      After creating ngrok config file you can create and manage ngrok service with various commands:

      .. code-block:: bash

         ngrok service install --config .config/ngrok/ngrok.yml
         ngrok service start / stop / restart / run / install / uninstall

4. Simply run the bot with a proper ``--adapter=`` CLI option (``local`` or ``remote``).
   
   .. code-block:: bash

      uv run src/main.py --adapter=local

   Now, while the bot is running, accounts can authorize it by opening these links (logged into the matching account).
   The bot saves their tokens to the database and subscribes to their EventSub events, no restart needed.

   * **Bot** - the bot's own account (``@IrenesBot``), so it can read and send chat messages, moderate, etc.
   * **Public** - broadcasters adding the bot to their channels (the same link as in :ref:`how_to_invite`).
   * **Personal** - my own account (``@Irene_Adler__``): the public scopes plus extras for my personal features.

   .. tab-set::

      .. tab-item:: Local

         Bot:

         .. oauth-link:: bot
            :adapter: local

         Public:

         .. oauth-link:: public
            :adapter: local

         Personal:

         .. oauth-link:: personal
            :adapter: local

      .. tab-item:: Ngrok

         Bot:

         .. oauth-link:: bot

         Public:

         .. oauth-link:: public

         Personal:

         .. oauth-link:: personal

   The links are built from the bot's code, so they always ask for the current scopes.
   You can also print them with ``uv run src/main.py oauth-links``
   (or ``make oauth`` for the local ones).

✅ Troubleshooting
##################

*  If some EventSub events stop arriving (e.g. the bot doesn't hear chat), restart the bot:
   on every start it subscribes to whatever its conduit is missing, including on a new conduit
   (a conduit with no connected shards is deleted after 72 hours).
   If Twitch revoked the subscriptions (e.g. after a password change on an account), the bot sends a Discord notification:
   re-authorize that account first, and authorizing the bot account itself resubscribes without a restart.
*  If Helix requests fail with ``401 Missing User OAUTH Token``, the bot has no token for that broadcaster anymore
   (e.g. it was revoked or failed to refresh). Re-authorize that account with its link from the :ref:`adapter_setup` section.
   A restart doesn't help with this one: the bot needs a working token for that account.
