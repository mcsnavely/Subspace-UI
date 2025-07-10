import base64

SYSTEM_PROPS_RESPONSE = '{"Properties":[{"Id":1,"Name":"SystemName","GroupId":2,"GroupName":"system",' \
                        '"Value":"Electric Gypsy"},{"Id":2,"Name":"SystemDescription","GroupId":2,' \
                        '"GroupName":"system","Value":"De-Centralize!"},{"Id":3,"Name":"SystemInfo",' \
                        '"GroupId":2,"GroupName":"system","Value":"mac pro"},{"Id":4,"Name":"SubspaceVersion",' \
                        '"GroupId":2,"GroupName":"system","Value":"0.1.0 alpha, April 2022"},{"Id":5,' \
                        '"Name":"SystemBanner","GroupId":2,"GroupName":"system","Value":""},{"Id":6,' \
                        '"Name":"OwnerName","GroupId":2,"GroupName":"system","Value":"jane owner"},{"Id":15,' \
                        '"Name":"OwnerAvatar","GroupId":2,"GroupName":"system","Value":" "}]}'

ALL_REMOTE_SYSTEMS_RESPONSE = ('[{"AddressBookId": 1, "SystemName": "Blue Tile Lounge", "IpAddress": "127.0.0.1:800", '
                               '"RemoteLoginId": 1, "UserId": "100", "UserName": "Eileen Dover", "Password": "abc"}, '
                               '{"AddressBookId": 2, "SystemName": "Black Ice", "IpAddress": "127.0.0.1:801", '
                               '"RemoteLoginId": 2, "UserId": "102", "UserName": "Eileen Dover", "Password": "abc"}, '
                               '{"AddressBookId": 3, "SystemName": "Glorified Answering Machine", "IpAddress": "127.0.0.1:802", '
                               '"RemoteLoginId": 3, "UserId": "103", "UserName": "Eileen Dover", "Password": "abc"}, '
                               '{"AddressBookId": 4, "SystemName": "werwewe", "IpAddress": "wer", "RemoteLoginId": 4, '
                               '"UserId": "wer", "UserName": "wer", "Password": "wer"}, {"AddressBookId": 5, '
                               '"SystemName": "Spitfire", "IpAddress": "10.10.10.10", "RemoteLoginId": 5, "UserId": "abc", '
                               '"UserName": "def", "Password": "ghi"}, {"AddressBookId": 6, "SystemName": "Castle Rock", '
                               '"IpAddress": "10.01.10.01:123", "RemoteLoginId": 6, "UserId": "someyoungguy", '
                               '"UserName": "youngguy", "Password": "creamofsomeyoungguy"}]')

PLUGINS_RESPONSE = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, \"GroupName\": \"plugins\", " \
                   "\"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}]}"

PLUGINS_RESPONSE_2 = "{\"Properties\":[{\"Id\": 15, \"Name\": \"Super Chat\", \"GroupId\": 3, \"GroupName\": \"plugins\", " \
                     "\"Value\": \"eyJWZXJzaW9uIjogIjEuMCIsICJLZXkiOiAiYWJjMTIzIiwgIkRlc2NyaXB0aW9uIjogIkNoYXQgd2l0aCBhbnlvbmUifQo=\"}, " \
                     "{\"Id\": 16, \"Name\": \"Operation Overkill ][\", \"GroupId\": 3, \"GroupName\": \"plugins\", " \
                     "\"Value\": \"eyJWZXJzaW9uIjogIjAuOTc3IGJldGEiLCAiS2V5IjogImFiYzEyMyIsICJEZXNjcmlwdGlvbiI6ICJ0ZXh0IFJQRyBnYW1lIn0K\"}]}"

ROLES_RESPONSE = "{\"Properties\": [{\"Id\": 9, \"Name\": \"SuperAdminRole\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                 "\"Value\": \"eyJJZCI6ICI5IiwgIk5hbWUiOiAiU3VwZXJBZG1pblJvbGUiLCAiRW5hYmxlZCI6IHRydWUsICJEYXRlQ3JlYXRlZCI6ICIiLCAiU3VwZXJBZG1pbiI6IHRydWUsICJWaWV3UHJvcHMiOiBmYWxzZSwgIkVkaXRQcm9wcyI6IGZhbHNlLCAiVmlld0ZlZWRzIjogZmFsc2UsICJTdWJzY3JpYmVGZWVkcyI6IGZhbHNlLCAiVmlld01lc3NhZ2VzIjogZmFsc2UsICJQb3N0TWVzc2FnZXMiOiBmYWxzZSwgIlVzZXJMb29rdXAiOiBmYWxzZSwgIkFsbFBsdWdpbnMiOiB0cnVlLCAiQ29ubmVjdFJlbW90ZWx5IjogdHJ1ZSwgIkxpbWl0Q29ublRpbWUiOiBmYWxzZSwgIk1pbnV0ZXNMaW1pdCI6ICIiLCAiTGltaXREYWlseUNvbm5zIjogZmFsc2UsICJNYXhEYWlseUNvbm5zIjogIiIsICJBY2Nlc3NpYmxlUGx1Z2lucyI6IFtdfQ==\"}, " \
                 "{\"Id\": 28, \"Name\": \"Guest\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                 "\"Value\": \"eyJJZCI6ICIyOCIsICJOYW1lIjogIkd1ZXN0IiwgIkVuYWJsZWQiOiB0cnVlLCAiRGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6Mzk6MDAiLCAiU3VwZXJBZG1pbiI6IGZhbHNlLCAiVmlld1Byb3BzIjogZmFsc2UsICJFZGl0UHJvcHMiOiBmYWxzZSwgIlZpZXdGZWVkcyI6IGZhbHNlLCAiU3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgIlZpZXdNZXNzYWdlcyI6IHRydWUsICJQb3N0TWVzc2FnZXMiOiB0cnVlLCAiVXNlckxvb2t1cCI6IHRydWUsICJBbGxQbHVnaW5zIjogZmFsc2UsICJDb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAiTGltaXRDb25uVGltZSI6IGZhbHNlLCAiTWludXRlc0xpbWl0IjogIiIsICJMaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIk1heERhaWx5Q29ubnMiOiAiIiwgIkFjY2Vzc2libGVQbHVnaW5zIjogWyIxNSJdfQ==\"}, " \
                 "{\"Id\": 29, \"Name\": \"Registered User\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                 "\"Value\": \"ICAgIHsiSWQiOiAiMjkiLCAiTmFtZSI6ICJSZWdpc3RlcmVkIFVzZXIiLCAiRW5hYmxlZCI6IHRydWUsICJEYXRlQ3JlYXRlZCI6ICIxMi8yMi8yMDIyLCAxOTo1Mzo0OSIsICJTdXBlckFkbWluIjogZmFsc2UsICJWaWV3UHJvcHMiOiBmYWxzZSwgIkVkaXRQcm9wcyI6IGZhbHNlLCAiVmlld0ZlZWRzIjogdHJ1ZSwgIlN1YnNjcmliZUZlZWRzIjogdHJ1ZSwgIlZpZXdNZXNzYWdlcyI6IHRydWUsICJQb3N0TWVzc2FnZXMiOiB0cnVlLCAiVXNlckxvb2t1cCI6IHRydWUsICJBbGxQbHVnaW5zIjogZmFsc2UsICJDb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAiTGltaXRDb25uVGltZSI6IHRydWUsICJNaW51dGVzTGltaXQiOiAiNjAiLCAiTGltaXREYWlseUNvbm5zIjogdHJ1ZSwgIk1heERhaWx5Q29ubnMiOiAiMyIsICJBY2Nlc3NpYmxlUGx1Z2lucyI6IFsiMTUiXX0K\"}" \
                 "]}"

ROLES_RESPONSE_2 = "{\"Properties\": [{\"Id\": 9, \"Name\": \"SuperAdminRole\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                   "\"Value\": \"eyJJZCI6ICI5IiwgIk5hbWUiOiAiU3VwZXJBZG1pblJvbGUiLCAiRW5hYmxlZCI6IHRydWUsICJEYXRlQ3JlYXRlZCI6ICIiLCAiU3VwZXJBZG1pbiI6IHRydWUsICJWaWV3UHJvcHMiOiBmYWxzZSwgIkVkaXRQcm9wcyI6IGZhbHNlLCAiVmlld0ZlZWRzIjogZmFsc2UsICJTdWJzY3JpYmVGZWVkcyI6IGZhbHNlLCAiVmlld01lc3NhZ2VzIjogZmFsc2UsICJQb3N0TWVzc2FnZXMiOiBmYWxzZSwgIlVzZXJMb29rdXAiOiBmYWxzZSwgIkFsbFBsdWdpbnMiOiB0cnVlLCAiQ29ubmVjdFJlbW90ZWx5IjogdHJ1ZSwgIkxpbWl0Q29ublRpbWUiOiBmYWxzZSwgIk1pbnV0ZXNMaW1pdCI6ICIiLCAiTGltaXREYWlseUNvbm5zIjogZmFsc2UsICJNYXhEYWlseUNvbm5zIjogIiIsICJBY2Nlc3NpYmxlUGx1Z2lucyI6IFtdfQ==\"}, " \
                   "{\"Id\": 28, \"Name\": \"Guest\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                   "\"Value\": \"eyJJZCI6ICIyOCIsICJOYW1lIjogIkd1ZXN0IiwgIkVuYWJsZWQiOiB0cnVlLCAiRGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6Mzk6MDAiLCAiU3VwZXJBZG1pbiI6IGZhbHNlLCAiVmlld1Byb3BzIjogZmFsc2UsICJFZGl0UHJvcHMiOiBmYWxzZSwgIlZpZXdGZWVkcyI6IGZhbHNlLCAiU3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgIlZpZXdNZXNzYWdlcyI6IHRydWUsICJQb3N0TWVzc2FnZXMiOiB0cnVlLCAiVXNlckxvb2t1cCI6IHRydWUsICJBbGxQbHVnaW5zIjogZmFsc2UsICJDb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAiTGltaXRDb25uVGltZSI6IGZhbHNlLCAiTWludXRlc0xpbWl0IjogIiIsICJMaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIk1heERhaWx5Q29ubnMiOiAiIiwgIkFjY2Vzc2libGVQbHVnaW5zIjogWyIxNSJdfQ==\"}, " \
                   "{\"Id\": 29, \"Name\": \"Registered User\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                   "\"Value\": \"eyJJZCI6ICIzMCIsICJOYW1lIjogIkJhbm5lZCBVc2VyIiwgIkVuYWJsZWQiOiB0cnVlLCAiRGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6NTM6NDkiLCAiU3VwZXJBZG1pbiI6IGZhbHNlLCAiVmlld1Byb3BzIjogZmFsc2UsICJFZGl0UHJvcHMiOiBmYWxzZSwgIlZpZXdGZWVkcyI6IGZhbHNlLCAiU3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgIlZpZXdNZXNzYWdlcyI6IGZhbHNlLCAiUG9zdE1lc3NhZ2VzIjogZmFsc2UsICJVc2VyTG9va3VwIjogZmFsc2UsICJBbGxQbHVnaW5zIjogZmFsc2UsICJDb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAiTGltaXRDb25uVGltZSI6IGZhbHNlLCAiTWludXRlc0xpbWl0IjogIiIsICJMaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIk1heERhaWx5Q29ubnMiOiAiIiwgIkFjY2Vzc2libGVQbHVnaW5zIjogW119Cg==\"}, " \
                   "{\"Id\": 30, \"Name\": \"Banned User\", \"GroupId\": 5, \"GroupName\": \"roles\", " \
                   "\"Value\": \"eyJJZCI6ICIzMCIsICJOYW1lIjogIkJhbm5lZCBVc2VyIiwgIkVuYWJsZWQiOiB0cnVlLCAiRGF0ZUNyZWF0ZWQiOiAiMTIvMjIvMjAyMiwgMTk6NTM6NDkiLCAiU3VwZXJBZG1pbiI6IGZhbHNlLCAiVmlld1Byb3BzIjogZmFsc2UsICJFZGl0UHJvcHMiOiBmYWxzZSwgIlZpZXdGZWVkcyI6IGZhbHNlLCAiU3Vic2NyaWJlRmVlZHMiOiBmYWxzZSwgIlZpZXdNZXNzYWdlcyI6IGZhbHNlLCAiUG9zdE1lc3NhZ2VzIjogZmFsc2UsICJVc2VyTG9va3VwIjogZmFsc2UsICJBbGxQbHVnaW5zIjogZmFsc2UsICJDb25uZWN0UmVtb3RlbHkiOiB0cnVlLCAiTGltaXRDb25uVGltZSI6IGZhbHNlLCAiTWludXRlc0xpbWl0IjogIiIsICJMaW1pdERhaWx5Q29ubnMiOiBmYWxzZSwgIk1heERhaWx5Q29ubnMiOiAiIiwgIkFjY2Vzc2libGVQbHVnaW5zIjogW119Cg==\"}" \
                   "]}"

USERS_RESPONSE = "{\"Properties\": [{\"Id\": 8, \"Name\": \"AdminGUI.User\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                 "\"Value\": \"eyJJZCI6IiIsIkZpcnN0TmFtZSI6IkFkbWluR1VJIiwiTGFzdE5hbWUiOiJVc2VyIiwiUGFzc3dvcmRIYXNoIjoiSEl2K2o0QWRlWFJjUmpIUW4vODJ5Q3FqZjhUTTVQeVVab1BYc3phMk1EST0iLCJJcEFkZHJlc3MiOiIxMjcuMC4wLjE6NTM2NjEiLCJGaXJzdExvZ0luIjoiMTY3MDY4NzIwOSIsIkxhc3RMb2dJbiI6IjE2NzE4MzQyNzIiLCJFeGNsdWRlRnJvbUxvb2t1cCI6dHJ1ZSwiQmFubmVkIjpmYWxzZSwiQmxhY2tMaXN0ZWQiOmZhbHNlLCJBc3NpZ25lZFJvbGVJZHMiOlsiOSJdfQ==\"}, " \
                 "{\"Id\": 23, \"Name\": \"Test.User 3\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                 "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciAzIiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IHRydWUsICJCbGFja0xpc3RlZCI6IHRydWUsICJBc3NpZ25lZFJvbGVJZHMiOiBbXX0=\"}, " \
                 "{\"Id\": 24, \"Name\": \"Test.User 4\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                 "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciA0IiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IHRydWUsICJCbGFja0xpc3RlZCI6IHRydWUsICJBc3NpZ25lZFJvbGVJZHMiOiBbXX0=\"}, " \
                 "{\"Id\": 25, \"Name\": \"Test.User 5\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                 "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciA1IiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IHRydWUsICJCbGFja0xpc3RlZCI6IHRydWUsICJBc3NpZ25lZFJvbGVJZHMiOiBbXX0=\"}, " \
                 "{\"Id\": 26, \"Name\": \"Test.User 6\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                 "\"Value\": \"eyJJZCI6ICIiLCAiRmlyc3ROYW1lIjogIlRlc3QiLCAiTGFzdE5hbWUiOiAiVXNlciA2IiwgIlBhc3N3b3JkSGFzaCI6ICIiLCAiSXBBZGRyZXNzIjogIiIsICJGaXJzdExvZ0luIjogIiIsICJMYXN0TG9nSW4iOiAiIiwgIkV4Y2x1ZGVGcm9tTG9va3VwIjogdHJ1ZSwgIkJhbm5lZCI6IGZhbHNlLCAiQmxhY2tMaXN0ZWQiOiBmYWxzZSwgIkFzc2lnbmVkUm9sZUlkcyI6IFtdfQ==\"}, " \
                 "{\"Id\": 27, \"Name\": \"Test.User 7\", \"GroupId\": 4, \"GroupName\": \"users\", " \
                 "\"Value\": \"eyJJZCI6ICIyNyIsICJGaXJzdE5hbWUiOiAiVGVzdCIsICJMYXN0TmFtZSI6ICJVc2VyIDciLCAiUGFzc3dvcmRIYXNoIjogIiIsICJJcEFkZHJlc3MiOiAiIiwgIkZpcnN0TG9nSW4iOiAiIiwgIkxhc3RMb2dJbiI6ICIiLCAiRXhjbHVkZUZyb21Mb29rdXAiOiB0cnVlLCAiQmFubmVkIjogZmFsc2UsICJCbGFja0xpc3RlZCI6IGZhbHNlLCAiQXNzaWduZWRSb2xlSWRzIjogW119\"}" \
                 "]}"

NOTIFICATION_EVENT = '{"EventType":"NOTIFICATIONS","Data":"[{\\"Id\\":1,\\"Subject\\":\\"Test Subject\\",\\"Message\\":\\"Hello World!\\",\\"Unread\\":true,\\"FromName\\":\\"Joe.Schmoe\\"}]"}'

NOTIFICATION_EVENT_2 = '{"EventType":"NOTIFICATIONS","Data":"[' \
                       '{\\"Id\\":1,\\"Subject\\":\\"Test Subject\\",\\"Message\\":\\"Hello World!\\",\\"Unread\\":true,\\"FromName\\":\\"Joe.Schmoe\\"},' \
                       '{\\"Id\\":2,\\"Subject\\":\\"Request for Access\\",\\"Message\\":\\"Hi! Would you please grant access to your system?\\",\\"Unread\\":true,\\"FromName\\":\\"Joe.Schmoe\\"},' \
                       '{\\"Id\\":3,\\"Subject\\":\\"Request for Access\\",\\"Message\\":\\"EncodedObject:eyJGaWVsZHMiOlt7Ik5hbWUiOiJGaXJzdCBOYW1lIiwiVmFsdWUiOiJhYmMiLCJUeXBlIjoxLCJQYXR0ZXJuIjoiXlthLXpBLVpcXGRcXC5cXC1cXF8gXSokIn0seyJOYW1lIjoiTGFzdCBOYW1lIiwiVmFsdWUiOiJkZWYiLCJUeXBlIjoxLCJQYXR0ZXJuIjoiXlthLXpBLVpcXGRcXC5cXC1cXF8gXSokIn0seyJOYW1lIjoiZU1haWwgQWRkcmVzcyIsIlZhbHVlIjoiZ2hpQGdtYWlsLmNvbSIsIlR5cGUiOjUsIlBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcX10qW2EtekEtWlxcZFxcLV1AW2EtekEtWlxcZF0rXFwuY29tfGVkdXxhcHB8bmV0JCJ9LHsiTmFtZSI6Ik5vdGUgdG8gU3lzT3AiLCJWYWx1ZSI6ImprbCIsIlR5cGUiOjIsIlBhdHRlcm4iOiJeW2EtekEtWlxcZFxcLlxcLVxcXyBcXCFcXChcXClcXF5cXCRcXCdAXFwlXFxcdTAwMjZcXCpdKiQifV19\\",\\"Unread\\":true,\\"FromName\\":\\"AdminGUI.User\\"}' \
                       ']"}'

NOTIFICATION_EVENT_3 = '{"EventType":"NOTIFICATIONS","Data":"[' \
                       '{\\"Id\\":1,\\"Subject\\":\\"Test Subject\\",\\"Message\\":\\"First Name: Jim\\\\n\\\\nLast Name: Smyth\\\\n\\\\neMail Address: j.smyth@example.com\\\\n\\\\nMessage; Testing\\",\\"Unread\\":false,\\"FromName\\":\\"Joe.Schmoe\\"},' \
                       '{\\"Id\\":2,\\"Subject\\":\\"Request for Access\\",\\"Message\\":\\"First Name: Jim\\\\n\\\\nLast Name: Smyth\\\\n\\\\neMail Address: j.smyth@example.com\\\\n\\\\nMessage; Testing\\",\\"Unread\\":true,\\"FromName\\":\\"Joe.Schmoe\\"}' \
                       ']"}'

ACCESS_FORM_RESPONSE = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"REQUEST_REGISTRATION_FORM","payloadType":0,' \
                       '"payload":"eyJGaWVsZHMiOlt7Ik5hbWUiOiJGaXJzdCBOYW1lIiwiVmFsdWUiOiIiLCJUeXBlIjoxLCJQYXR0ZXJuIjoiXlthLXpBLVpcXGRcXC5cXC1cXF8gXSokIn0seyJOYW1lIjoiTGFzdCBOYW1lIiwiVmFsdWUiOiIiLCJUeXBlIjoxLCJQYXR0ZXJuIjoiXlthLXpBLVpcXGRcXC5cXC1cXF8gXSokIn0seyJOYW1lIjoiZU1haWwgQWRkcmVzcyIsIlZhbHVlIjoiIiwiVHlwZSI6NSwiUGF0dGVybiI6Il5bYS16QS1aXFxkXFwuXFwtXFxfXSpbYS16QS1aXFxkXFwtXUBbYS16QS1aXFxkXStcXC5jb218ZWR1fGFwcHxuZXQkIn0seyJOYW1lIjoiTm90ZSB0byBTeXNPcCIsIlZhbHVlIjoiIiwiVHlwZSI6MiwiUGF0dGVybiI6Il5bYS16QS1aXFxkXFwuXFwtXFxfIFxcIVxcKFxcKVxcXlxcJFxcJ0BcXCVcXFx1MDAyNlxcKl0qJCJ9XX0=",' \
                       '"responseCode":"OK","errorMessage":""}'

ACCESS_FORM_ACCEPTED = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"PROCESS_REGISTRATION_FORM","payloadType":0,' \
                       '"payload":"","responseCode":"OK","errorMessage":""}'

ACCESS_FORM_REJECTED = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"PROCESS_REGISTRATION_FORM","payloadType":0,' \
                       '"payload":"","responseCode":"BAD_REQUEST","errorMessage":"Invalid eMail Address"}'

ENCODED_PAYLOAD_RESPONSE = '{"originalRequestId":"","requestId":"test_4","processingKey":"","originator":"AdminComponent","originatorType":0,' \
                       '"targetType":1,"targetKey":"127.0.0.1:55028","targetAction":"TEST_RESPONSE","payloadType":0,' \
                       '"payload":"eyJGaWVsZHMiOlt7Ik5hbWUiOiJGaXJzdCBOYW1lIiwiVmFsdWUiOiIiLCJUeXBlIjoxLCJQYXR0ZXJuIjoiXlthLXpBLVpcXGRcXC5cXC1cXF8gXSokIn0seyJOYW1lIjoiTGFzdCBOYW1lIiwiVmFsdWUiOiIiLCJUeXBlIjoxLCJQYXR0ZXJuIjoiXlthLXpBLVpcXGRcXC5cXC1cXF8gXSokIn0seyJOYW1lIjoiZU1haWwgQWRkcmVzcyIsIlZhbHVlIjoiIiwiVHlwZSI6NSwiUGF0dGVybiI6Il5bYS16QS1aXFxkXFwuXFwtXFxfXSpbYS16QS1aXFxkXFwtXUBbYS16QS1aXFxkXStcXC5jb218ZWR1fGFwcHxuZXQkIn0seyJOYW1lIjoiTm90ZSB0byBTeXNPcCIsIlZhbHVlIjoiIiwiVHlwZSI6MiwiUGF0dGVybiI6Il5bYS16QS1aXFxkXFwuXFwtXFxfIFxcIVxcKFxcKVxcXlxcJFxcJ0BcXCVcXFx1MDAyNlxcKl0qJCJ9XX0=",' \
                       '"responseCode":"OK","errorMessage":""}'

REMOTE_ALL_SYSTEMS_PAYLOAD = '[{"AddressBookId": 1, "SystemName": "Blue Tile Lounge", "IpAddress": "127.0.0.1:800", "RemoteLoginId": 1, "UserId": "100", "UserName": "Eileen Dover", "Password": "abc"}, ' \
                             '{"AddressBookId": 2, "SystemName": "Black Ice", "IpAddress": "127.0.0.1:801", "RemoteLoginId": 2, "UserId": "102", "UserName": "Eileen Dover", "Password": "abc"}, ' \
                             '{"AddressBookId": 3, "SystemName": "Glorified Answering Machine", "IpAddress": "127.0.0.1:802", "RemoteLoginId": 3, "UserId": "103", "UserName": "Eileen Dover", "Password": "abc"}]'

WELCOME_ALL_ASSETS_PAYLOAD = '[{"Id":1,"Sequence":1,"ContentType":1,"Content":"RWxlY3RyaWMgR3lwc3kK"},{"Id":2,"Sequence":2,"ContentType":1,"Content":"U3lzdGVtIEluZm8K"}]'

USER_SEARCH_SINGLE_RESPONSE = '{"RespondingIpAddress":"","RespondingSystemName":"","MatchingIps":["AdminGUI,User:10.0.0.1"]}'

USER_SEARCH_MULTIPLE_RESPONSE_WITH_DUPES = '{"RespondingIpAddress":"","RespondingSystemName":"","MatchingIps":["AdminGUI,User:10.0.0.1", "AdminGUI,User:10.0.0.1", "Coyote,Wiley:10.0.50.9"]}'

AVAILABLE_SERVICES_PAYLOAD = '{"AvailableServices":[{"Id":1,"ComponentName":"SixDegreesComponent","TargetAction":"FIND_USER","Description":"Search for users across known systems."}]}'

