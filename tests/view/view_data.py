# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import json


CLIENT_SERVICES_PAYLOAD = json.dumps({"availableServices": [
    {"componentName": component, "targetAction": action}
    for component, actions in {
        "WelcomeComponent": ("GET_ALL_WELCOME_ENTRIES",),
        "AdminComponent": ("GET_ALL_USERS", "GET_ALL_USERS_WITH_STATUS", "DISCONNECT_USERS",
                           "REQUEST_REGISTRATION_FORM", "PROCESS_REGISTRATION_FORM",
                           "REGISTRATION_ACCEPTED", "REGISTRATION_REJECTED"),
        "AddressBookComponent": ("GET_ALL_ENTRIES", "ADD_ENTRY", "REMOVE_ENTRY", "UPDATE_ENTRY"),
        "SixDegreesComponent": ("FIND_USER", "FIND_USER_RESPONSE"),
        "MessageBoardComponent": ("GET_TOPICS", "GET_MESSAGES_BY_TOPIC", "ADD_TOPIC", "UPDATE_TOPIC", "DELETE_TOPIC",
                                  "ADD_MESSAGE", "UPDATE_MESSAGE", "DELETE_MESSAGE"),
        "ChatComponent": ("GET_CREATED_ROOMS", "GET_JOINED_ROOMS", "START_ROOM", "JOIN_ROOM",
                          "INVITE_TO_ROOM", "LEAVE_ROOM", "DELETE_ROOM", "KICK_ROOM_MEMBER",
                          "SEND_MESSAGE", "IGNORE_ROOM_INVITE"),
        "NotificationComponent": ("GET_NOTIFICATIONS_FOR_USER", "CREATE_NOTIFICATION",
                                  "DELETE_USER_NOTIFICATION", "MARK_NOTIFICATION"),
        "FileComponent": ("GET_FILE_ENTRIES", "BEGIN_FILE_DOWNLOAD", "READ_FILE_CHUNK",
                          "CANCEL_FILE_DOWNLOAD", "BEGIN_FILE_UPLOAD", "WRITE_FILE_CHUNK",
                          "COMPLETE_FILE_UPLOAD", "CANCEL_FILE_UPLOAD"),
        "PluginComponent": ("GET_PLUGINS",),
    }.items()
    for action in actions
]})


SYSTEM_PROPS_RESPONSE = '{"properties":[{"id":1,"name":"SystemName","groupId":2,"groupName":"system",' \
                        '"value":"Electric Gypsy"},{"id":2,"name":"SystemDescription","groupId":2,' \
                        '"groupName":"system","value":"De-Centralize!"},{"id":3,"name":"SystemInfo",' \
                        '"groupId":2,"groupName":"system","value":"test host"},{"id":5,' \
                        '"name":"SystemBanner","groupId":2,"groupName":"system","value":""},{"id":6,' \
                        '"name":"OwnerName","groupId":2,"groupName":"system","value":"jane owner"},{"id":15,' \
                        '"name":"OwnerAvatar","groupId":2,"groupName":"system","value":" "}]}'

ALL_REMOTE_SYSTEMS_RESPONSE = ('[{"addressBookId": 1, "systemName": "Blue Tile Lounge", "ipAddress": "127.0.0.1:800", '
                               '"remoteLoginId": 1, "userId": "100", "userName": "Eileen Dover", "password": "abc"}, '
                               '{"addressBookId": 2, "systemName": "Black Ice", "ipAddress": "127.0.0.1:801", '
                               '"remoteLoginId": 2, "userId": "102", "userName": "Eileen Dover", "password": "abc"}, '
                               '{"addressBookId": 3, "systemName": "Glorified Answering Machine", "ipAddress": "127.0.0.1:802", '
                               '"remoteLoginId": 3, "userId": "103", "userName": "Eileen Dover", "password": "abc"}, '
                               '{"addressBookId": 4, "systemName": "werwewe", "ipAddress": "wer", "remoteLoginId": 4, '
                               '"userId": "wer", "userName": "wer", "password": "wer"}, {"addressBookId": 5, '
                               '"systemName": "Spitfire", "ipAddress": "10.10.10.10", "remoteLoginId": 5, "userId": "abc", '
                               '"userName": "def", "password": "ghi"}, {"addressBookId": 6, "systemName": "Castle Rock", '
                               '"ipAddress": "10.01.10.01:123", "remoteLoginId": 6, "userId": "someyoungguy", '
                               '"userName": "youngguy", "password": "creamofsomeyoungguy"}]')

PLUGINS_RESPONSE = "{\"properties\":[{\"id\": 15, \"name\": \"Super Chat\", \"groupId\": 3, \"groupName\": \"plugins\", " \
                   "\"value\": \"eyJ2ZXJzaW9uIjogIjEuMCIsICJrZXkiOiAiYWJjMTIzIiwgImRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

PLUGINS_RESPONSE_2 = "{\"properties\":[{\"id\": 15, \"name\": \"Super Chat\", \"groupId\": 3, \"groupName\": \"plugins\", " \
                     "\"value\": \"eyJ2ZXJzaW9uIjogIjEuMCIsICJrZXkiOiAiYWJjMTIzIiwgImRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}, " \
                     "{\"id\": 16, \"name\": \"Operation Overkill ][\", \"groupId\": 3, \"groupName\": \"plugins\", " \
                     "\"value\": \"eyJ2ZXJzaW9uIjogIjAuOTc3IGJldGEiLCAia2V5IjogImFiYzEyMyIsICJkZXNjcmlwdGlvbiI6ICJ0ZXh0IFJQRyBnYW1lIn0K\"}]}"

ROLES_RESPONSE = "{\"properties\": [{\"id\": 9, \"name\": \"SuperAdminRole\", \"groupId\": 5, \"groupName\": \"roles\", " \
                 "\"value\": \"eyJpZCI6ICI5IiwgIm5hbWUiOiAiU3VwZXJBZG1pblJvbGUiLCAiZW5hYmxlZCI6IHRydWUsICJkYXRlQ3JlYXRlZCI6ICIiLCAic3VwZXJBZG1pbiI6IHRydWUsICJ2aWV3UHJvcHMiOiBmYWxzZSwgImVkaXRQcm9wcyI6IGZhbHNlLCAidmlld0ZlZWRzIjogZmFsc2UsICJzdWJzY3JpYmVGZWVkcyI6IGZhbHNlLCAidmlld01lc3NhZ2VzIjogZmFsc2UsICJwb3N0TWVzc2FnZXMiOiBmYWxzZSwgInVzZXJMb29rdXAiOiBmYWxzZSwgImFsbFBsdWdpbnMiOiB0cnVlLCAiY29ubmVjdFJlbW90ZWx5IjogdHJ1ZSwgImxpbWl0Q29ublRpbWUiOiBmYWxzZSwgIm1pbnV0ZXNMaW1pdCI6ICIiLCAibGltaXREYWlseUNvbm5zIjogZmFsc2UsICJtYXhEYWlseUNvbm5zIjogIiIsICJhY2Nlc3NpYmxlUGx1Z2lucyI6IFtdfQo=\"}, " \
                 "{\"id\": 28, \"name\": \"Guest\", \"groupId\": 5, \"groupName\": \"roles\", " \
                 "\"value\": \"eyJpZCI6ICIyOCIsICJuYW1lIjogIkd1ZXN0IiwgImVuYWJsZWQiOiB0cnVlLCAiZGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6Mzk6MDAiLCAic3VwZXJBZG1pbiI6IGZhbHNlLCAidmlld1Byb3BzIjogZmFsc2UsICJlZGl0UHJvcHMiOiBmYWxzZSwgInZpZXdGZWVkcyI6IGZhbHNlLCAic3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgInZpZXdNZXNzYWdlcyI6IHRydWUsICJwb3N0TWVzc2FnZXMiOiB0cnVlLCAidXNlckxvb2t1cCI6IHRydWUsICJhbGxQbHVnaW5zIjogZmFsc2UsICJjb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAibGltaXRDb25uVGltZSI6IGZhbHNlLCAibWludXRlc0xpbWl0IjogIiIsICJsaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIm1heERhaWx5Q29ubnMiOiAiIiwgImFjY2Vzc2libGVQbHVnaW5zIjogWyIxNSJdfQo=\"}, " \
                 "{\"id\": 29, \"name\": \"Registered User\", \"groupId\": 5, \"groupName\": \"roles\", " \
                 "\"value\": \"eyJpZCI6ICIyOSIsICJuYW1lIjogIlJlZ2lzdGVyZWQgVXNlciIsICJlbmFibGVkIjogdHJ1ZSwgImRhdGVDcmVhdGVkIjogIjEyLzIyLzIwMjIsIDE5OjUzOjQ5IiwgInN1cGVyQWRtaW4iOiBmYWxzZSwgInZpZXdQcm9wcyI6IGZhbHNlLCAiZWRpdFByb3BzIjogZmFsc2UsICJ2aWV3RmVlZHMiOiB0cnVlLCAic3Vic2NyaWJlRmVlZHMiOiB0cnVlLCAidmlld01lc3NhZ2VzIjogdHJ1ZSwgInBvc3RNZXNzYWdlcyI6IHRydWUsICJ1c2VyTG9va3VwIjogdHJ1ZSwgImFsbFBsdWdpbnMiOiBmYWxzZSwgImNvbm5lY3RSZW1vdGVseSI6IHRydWUsICJsaW1pdENvbm5UaW1lIjogdHJ1ZSwgIm1pbnV0ZXNMaW1pdCI6ICI2MCIsICJsaW1pdERhaWx5Q29ubnMiOiB0cnVlLCAibWF4RGFpbHlDb25ucyI6ICIzIiwgImFjY2Vzc2libGVQbHVnaW5zIjogWyIxNSJdfQo=\"}" \
                 "]}"

ROLES_RESPONSE_2 = "{\"properties\": [{\"id\": 9, \"name\": \"SuperAdminRole\", \"groupId\": 5, \"groupName\": \"roles\", " \
                   "\"value\": \"eyJpZCI6ICI5IiwgIm5hbWUiOiAiU3VwZXJBZG1pblJvbGUiLCAiZW5hYmxlZCI6IHRydWUsICJkYXRlQ3JlYXRlZCI6ICIiLCAic3VwZXJBZG1pbiI6IHRydWUsICJ2aWV3UHJvcHMiOiBmYWxzZSwgImVkaXRQcm9wcyI6IGZhbHNlLCAidmlld0ZlZWRzIjogZmFsc2UsICJzdWJzY3JpYmVGZWVkcyI6IGZhbHNlLCAidmlld01lc3NhZ2VzIjogZmFsc2UsICJwb3N0TWVzc2FnZXMiOiBmYWxzZSwgInVzZXJMb29rdXAiOiBmYWxzZSwgImFsbFBsdWdpbnMiOiB0cnVlLCAiY29ubmVjdFJlbW90ZWx5IjogdHJ1ZSwgImxpbWl0Q29ublRpbWUiOiBmYWxzZSwgIm1pbnV0ZXNMaW1pdCI6ICIiLCAibGltaXREYWlseUNvbm5zIjogZmFsc2UsICJtYXhEYWlseUNvbm5zIjogIiIsICJhY2Nlc3NpYmxlUGx1Z2lucyI6IFtdfQo=\"}, " \
                   "{\"id\": 28, \"name\": \"Guest\", \"groupId\": 5, \"groupName\": \"roles\", " \
                   "\"value\": \"eyJpZCI6ICIyOCIsICJuYW1lIjogIkd1ZXN0IiwgImVuYWJsZWQiOiB0cnVlLCAiZGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6Mzk6MDAiLCAic3VwZXJBZG1pbiI6IGZhbHNlLCAidmlld1Byb3BzIjogZmFsc2UsICJlZGl0UHJvcHMiOiBmYWxzZSwgInZpZXdGZWVkcyI6IGZhbHNlLCAic3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgInZpZXdNZXNzYWdlcyI6IHRydWUsICJwb3N0TWVzc2FnZXMiOiB0cnVlLCAidXNlckxvb2t1cCI6IHRydWUsICJhbGxQbHVnaW5zIjogZmFsc2UsICJjb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAibGltaXRDb25uVGltZSI6IGZhbHNlLCAibWludXRlc0xpbWl0IjogIiIsICJsaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIm1heERhaWx5Q29ubnMiOiAiIiwgImFjY2Vzc2libGVQbHVnaW5zIjogWyIxNSJdfQo=\"}, " \
                   "{\"id\": 29, \"name\": \"Registered User\", \"groupId\": 5, \"groupName\": \"roles\", " \
                   "\"value\": \"eyJpZCI6ICIzMCIsICJuYW1lIjogIkJhbm5lZCBVc2VyIiwgImVuYWJsZWQiOiB0cnVlLCAiZGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6NTM6NDkiLCAic3VwZXJBZG1pbiI6IGZhbHNlLCAidmlld1Byb3BzIjogZmFsc2UsICJlZGl0UHJvcHMiOiBmYWxzZSwgInZpZXdGZWVkcyI6IGZhbHNlLCAic3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgInZpZXdNZXNzYWdlcyI6IGZhbHNlLCAicG9zdE1lc3NhZ2VzIjogZmFsc2UsICJ1c2VyTG9va3VwIjogZmFsc2UsICJhbGxQbHVnaW5zIjogZmFsc2UsICJjb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAibGltaXRDb25uVGltZSI6IGZhbHNlLCAibWludXRlc0xpbWl0IjogIiIsICJsaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIm1heERhaWx5Q29ubnMiOiAiIiwgImFjY2Vzc2libGVQbHVnaW5zIjogW119Cg==\"}, " \
                   "{\"id\": 30, \"name\": \"Banned User\", \"groupId\": 5, \"groupName\": \"roles\", " \
                   "\"value\": \"eyJpZCI6ICIzMCIsICJuYW1lIjogIkJhbm5lZCBVc2VyIiwgImVuYWJsZWQiOiB0cnVlLCAiZGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6NTM6NDkiLCAic3VwZXJBZG1pbiI6IGZhbHNlLCAidmlld1Byb3BzIjogZmFsc2UsICJlZGl0UHJvcHMiOiBmYWxzZSwgInZpZXdGZWVkcyI6IGZhbHNlLCAic3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgInZpZXdNZXNzYWdlcyI6IGZhbHNlLCAicG9zdE1lc3NhZ2VzIjogZmFsc2UsICJ1c2VyTG9va3VwIjogZmFsc2UsICJhbGxQbHVnaW5zIjogZmFsc2UsICJjb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAibGltaXRDb25uVGltZSI6IGZhbHNlLCAibWludXRlc0xpbWl0IjogIiIsICJsaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIm1heERhaWx5Q29ubnMiOiAiIiwgImFjY2Vzc2libGVQbHVnaW5zIjogW119Cg==\"}" \
                   "]}"

USERS_RESPONSE = "{\"properties\": [{\"id\": 8, \"name\": \"AdminGUI.User\", \"groupId\": 4, \"groupName\": \"users\", " \
                 "\"value\": \"eyJpZCI6IiIsImZpcnN0TmFtZSI6IkFkbWluR1VJIiwibGFzdE5hbWUiOiJVc2VyIiwicGFzc3dvcmRIYXNoIjoiSEl2K2o0QWRlWFJjUmpIUW4vODJ5Q3FqZjhUTTVQeVVab1BYc3phMk1EST0iLCJpcEFkZHJlc3MiOiIxMjcuMC4wLjE6NTM2NjEiLCJmaXJzdExvZ0luIjoiMTY3MDY4NzIwOSIsImxhc3RMb2dJbiI6IjE2NzE4MzQyNzIiLCJleGNsdWRlRnJvbUxvb2t1cCI6dHJ1ZSwiYmFubmVkIjpmYWxzZSwiYmxhY2tMaXN0ZWQiOmZhbHNlLCJhc3NpZ25lZFJvbGVJZHMiOlsiOSJdfQo=\"}, " \
                 "{\"id\": 23, \"name\": \"Test.User 3\", \"groupId\": 4, \"groupName\": \"users\", " \
                 "\"value\": \"eyJpZCI6ICIiLCAiZmlyc3ROYW1lIjogIlRlc3QiLCAibGFzdE5hbWUiOiAiVXNlciAzIiwgInBhc3N3b3JkSGFzaCI6ICIiLCAiaXBBZGRyZXNzIjogIiIsICJmaXJzdExvZ0luIjogIiIsICJsYXN0TG9nSW4iOiAiIiwgImV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgImJhbm5lZCI6IHRydWUsICJibGFja0xpc3RlZCI6IHRydWUsICJhc3NpZ25lZFJvbGVJZHMiOiBbXX0K\"}, " \
                 "{\"id\": 24, \"name\": \"Test.User 4\", \"groupId\": 4, \"groupName\": \"users\", " \
                 "\"value\": \"eyJpZCI6ICIiLCAiZmlyc3ROYW1lIjogIlRlc3QiLCAibGFzdE5hbWUiOiAiVXNlciA0IiwgInBhc3N3b3JkSGFzaCI6ICIiLCAiaXBBZGRyZXNzIjogIiIsICJmaXJzdExvZ0luIjogIiIsICJsYXN0TG9nSW4iOiAiIiwgImV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgImJhbm5lZCI6IHRydWUsICJibGFja0xpc3RlZCI6IHRydWUsICJhc3NpZ25lZFJvbGVJZHMiOiBbXX0K\"}, " \
                 "{\"id\": 25, \"name\": \"Test.User 5\", \"groupId\": 4, \"groupName\": \"users\", " \
                 "\"value\": \"eyJpZCI6ICIiLCAiZmlyc3ROYW1lIjogIlRlc3QiLCAibGFzdE5hbWUiOiAiVXNlciA1IiwgInBhc3N3b3JkSGFzaCI6ICIiLCAiaXBBZGRyZXNzIjogIiIsICJmaXJzdExvZ0luIjogIiIsICJsYXN0TG9nSW4iOiAiIiwgImV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgImJhbm5lZCI6IHRydWUsICJibGFja0xpc3RlZCI6IHRydWUsICJhc3NpZ25lZFJvbGVJZHMiOiBbXX0K\"}, " \
                 "{\"id\": 26, \"name\": \"Test.User 6\", \"groupId\": 4, \"groupName\": \"users\", " \
                 "\"value\": \"eyJpZCI6ICIiLCAiZmlyc3ROYW1lIjogIlRlc3QiLCAibGFzdE5hbWUiOiAiVXNlciA2IiwgInBhc3N3b3JkSGFzaCI6ICIiLCAiaXBBZGRyZXNzIjogIiIsICJmaXJzdExvZ0luIjogIiIsICJsYXN0TG9nSW4iOiAiIiwgImV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgImJhbm5lZCI6IGZhbHNlLCAiYmxhY2tMaXN0ZWQiOiBmYWxzZSwgImFzc2lnbmVkUm9sZUlkcyI6IFtdfQo=\"}, " \
                 "{\"id\": 27, \"name\": \"Test.User 7\", \"groupId\": 4, \"groupName\": \"users\", " \
                 "\"value\": \"eyJpZCI6ICIyNyIsICJmaXJzdE5hbWUiOiAiVGVzdCIsICJsYXN0TmFtZSI6ICJVc2VyIDciLCAicGFzc3dvcmRIYXNoIjogIiIsICJpcEFkZHJlc3MiOiAiIiwgImZpcnN0TG9nSW4iOiAiIiwgImxhc3RMb2dJbiI6ICIiLCAiZXhjbHVkZUZyb21Mb29rdXAiOiB0cnVlLCAiYmFubmVkIjogZmFsc2UsICJibGFja0xpc3RlZCI6IGZhbHNlLCAiYXNzaWduZWRSb2xlSWRzIjogW119Cg==\"}" \
                 "]}"

NOTIFICATION_EVENT = '{"eventType":"NOTIFICATIONS","data": { "notifications": [{"id":1,"subject":"Test Subject","message":"Hello World!","unread":true,"fromUserId":"Joe.Schmoe"}]}}'

NOTIFICATION_EVENT_2 = '{"eventType":"NOTIFICATIONS","data": { "notifications": [' \
                       '{"id":1,"subject":"Test Subject","message":"Hello World!","unread":true,"fromUserId":"Joe.Schmoe"},' \
                       '{"id":2,"subject":"Request for Access","message":"Hi! Would you please grant access to your system?","unread":true,"fromUserId":"Joe.Schmoe"},' \
                       '{"id":3,"subject":"Request for Access","message":"EncodedObject:eyJmb3JtIjp7ImZpZWxkcyI6W3sibmFtZSI6IkZpcnN0IE5hbWUiLCJ2YWx1ZSI6ImFhYSIsInR5cGUiOjEsInBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcXyBdezIsNTB9JCJ9LHsibmFtZSI6Ikxhc3QgTmFtZSIsInZhbHVlIjoiYmJiIiwidHlwZSI6MSwicGF0dGVybiI6Il5bYS16QS1aXFxkXFwuXFwtXFxfIF17Miw1MH0kIn0seyJuYW1lIjoiZU1haWwgQWRkcmVzcyIsInZhbHVlIjoiai5zbXl0aEBleGFtcGxlLmNvbSIsInR5cGUiOjUsInBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcX10qW2EtekEtWlxcZFxcLV1AW2EtekEtWlxcZF0rXFwuY29tfGVkdXxhcHB8bmV0JCJ9LHsibmFtZSI6Ik5vdGUgdG8gU3lzT3AiLCJ2YWx1ZSI6IiIsInR5cGUiOjIsInBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcXyBcXCFcXChcXClcXF5cXCRcXCdAXFwlXFwmXFwqXSokIn1dfX0=","unread":true,"fromUserId":"AdminGUI.User"}' \
                       '] } }'

NOTIFICATION_EVENT_3 = '{"eventType":"NOTIFICATIONS","data": { "notifications": [' \
                       '{"id":1,"subject":"Test Subject","message":"First Name: Jim\\n\\nLast Name: Smyth\\n\\neMail Address: j.smyth@example.com\\n\\nMessage; Testing","unread":false,"fromUserId":"Joe.Schmoe"},' \
                       '{"id":2,"subject":"Request for Access","message":"First Name: Jim\\n\\nLast Name: Smyth\\n\\neMail Address: j.smyth@example.com\\n\\nMessage; Testing","unread":true,"fromUserId":"Joe.Schmoe"}' \
                       '] } }'

ACCESS_FORM_RESPONSE = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"REQUEST_REGISTRATION_FORM","payloadType":0,' \
                       '"payload":"eyJmaWVsZHMiOlt7Im5hbWUiOiJGaXJzdCBOYW1lIiwidmFsdWUiOiIiLCJ0eXBlIjoxLCJwYXR0ZXJuIjoiXlthLXpBLVpcZFwuXC1cXyBdKiQifSx7Im5hbWUiOiJMYXN0IE5hbWUiLCJ2YWx1ZSI6IiIsInR5cGUiOjEsInBhdHRlcm4iOiJeW2EtekEtWlxkXC5cLVxfIF0qJCJ9LHsibmFtZSI6ImVNYWlsIEFkZHJlc3MiLCJ2YWx1ZSI6IiIsInR5cGUiOjUsInBhdHRlcm4iOiJeW2EtekEtWlxkXC5cLVxfXSpbYS16QS1aXGRcLV1AW2EtekEtWlxkXStcLmNvbXxlZHV8YXBwfG5ldCQifSx7Im5hbWUiOiJOb3RlIHRvIFN5c09wIiwidmFsdWUiOiIiLCJ0eXBlIjoyLCJwYXR0ZXJuIjoiXlthLXpBLVpcZFwuXC1cXyBcIVwoXClcXlwkQFwlXCZcKl0qJCJ9XX0K",' \
                       '"responseCode":"OK","errorMessage":""}'

ACCESS_FORM_ACCEPTED = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"PROCESS_REGISTRATION_FORM","payloadType":0,' \
                       '"payload":"","responseCode":"OK","errorMessage":""}'

ACCESS_FORM_REJECTED = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"PROCESS_REGISTRATION_FORM","payloadType":0,' \
                       '"payload":"","responseCode":"BAD_REQUEST","errorMessage":"Invalid eMail Address"}'

ENCODED_PAYLOAD_RESPONSE = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"TEST_RESPONSE","payloadType":0,' \
                       '"payload":"eyJmaWVsZHMiOlt7Im5hbWUiOiJGaXJzdCBOYW1lIiwidmFsdWUiOiIiLCJ0eXBlIjoxLCJwYXR0ZXJuIjoiXlthLXpBLVpcZFwuXC1cXyBdKiQifSx7Im5hbWUiOiJMYXN0IE5hbWUiLCJ2YWx1ZSI6IiIsInR5cGUiOjEsInBhdHRlcm4iOiJeW2EtekEtWlxkXC5cLVxfIF0qJCJ9LHsibmFtZSI6ImVNYWlsIEFkZHJlc3MiLCJ2YWx1ZSI6IiIsInR5cGUiOjUsInBhdHRlcm4iOiJeW2EtekEtWlxkXC5cLVxfXSpbYS16QS1aXGRcLV1AW2EtekEtWlxkXStcLmNvbXxlZHV8YXBwfG5ldCQifSx7Im5hbWUiOiJOb3RlIHRvIFN5c09wIiwidmFsdWUiOiIiLCJ0eXBlIjoyLCJwYXR0ZXJuIjoiXlthLXpBLVpcZFwuXC1cXyBcIVwoXClcXlwkQFwlXCZcKl0qJCJ9XX0K",' \
                       '"responseCode":"OK","errorMessage":""}'

REMOTE_ALL_SYSTEMS_PAYLOAD = '[{"addressBookId": 1, "systemName": "Blue Tile Lounge", "ipAddress": "127.0.0.1:800", "remoteLoginId": 1, "userId": "100", "userName": "Eileen Dover", "password": "abc"}, ' \
                             '{"addressBookId": 2, "systemName": "Black Ice", "ipAddress": "127.0.0.1:801", "remoteLoginId": 2, "userId": "102", "userName": "Eileen Dover", "password": "abc"}, ' \
                             '{"addressBookId": 3, "systemName": "Glorified Answering Machine", "ipAddress": "127.0.0.1:802", "remoteLoginId": 3, "userId": "103", "userName": "Eileen Dover", "password": "abc"}]'

WELCOME_ALL_ASSETS_PAYLOAD = '[{"id":1,"sequence":1,"contentType":1,"content":"RWxlY3RyaWMgR3lwc3kK"},{"id":2,"sequence":2,"contentType":1,"content":"U3lzdGVtIEluZm8K"}]'

USER_SEARCH_SINGLE_RESPONSE = '{"respondingIpAddress":"","respondingSystemName":"","matchingIps":["AdminGUI,User:10.0.0.1"]}'

USER_SEARCH_MULTIPLE_RESPONSE_WITH_DUPES = '{"respondingIpAddress":"","respondingSystemName":"","matchingIps":["AdminGUI,User:10.0.0.1", "AdminGUI,User:10.0.0.1", "Coyote,Wiley:10.0.50.9"]}'

# same user on two systems, plus a match without a known system (falls back to the UNKNOWN labels)
USER_SEARCH_RESPONSE_WITH_MATCH_SYSTEMS = ('{"respondingIpAddress":"10.0.0.1:1776","respondingSystemName":"Alpha",'
                                           '"matchingIps":["John,Smith:10.0.50.9","AdminGUI,User:10.0.0.1"],"matches":['
                                           '{"firstName":"John","lastName":"Smith","ipAddress":"10.0.50.9",'
                                           '"systemName":"Bravo","systemAddress":"10.0.0.2:1777"},'
                                           '{"firstName":"John","lastName":"Smith","ipAddress":"10.0.50.9",'
                                           '"systemName":"Charlie","systemAddress":"10.0.0.3:1778"},'
                                           '{"firstName":"AdminGUI","lastName":"User","ipAddress":"10.0.0.1",'
                                           '"systemName":"","systemAddress":""}]}')

# the same user on two servers sharing the default name and address, told apart only by their system ids
USER_SEARCH_RESPONSE_WITH_TWIN_SYSTEMS = ('{"respondingIpAddress":"127.0.0.1:1776","respondingSystemName":"Electric Gypsy",'
                                          '"matchingIps":["Joe,Schmoe:127.0.0.1"],"matches":['
                                          '{"firstName":"Joe","lastName":"Schmoe","ipAddress":"127.0.0.1",'
                                          '"systemName":"Electric Gypsy","systemAddress":"127.0.0.1:1776","systemId":"id-1"},'
                                          '{"firstName":"Joe","lastName":"Schmoe","ipAddress":"127.0.0.1",'
                                          '"systemName":"Electric Gypsy","systemAddress":"127.0.0.1:1776","systemId":"id-2"}]}')

AVAILABLE_SERVICES_PAYLOAD = '{"availableServices":[{"id":1,"componentName":"SixDegreesComponent","targetAction":"FIND_USER","description":"Search for users across known systems."}]}'

