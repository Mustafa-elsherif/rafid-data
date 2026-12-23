import pytest

from rafid.source import scan

# Each layout the publisher used, in miniature.
FILES = {
    "01-22-2020.csv": "Province/State,Country/Region,Last Update,Confirmed,Deaths,Recovered\n"
    "Hubei,Mainland China,1/22/2020 17:00,444,,\n"
    ",South Korea,1/22/2020 17:00,1,,\n",
    "01-23-2020.csv": "\ufeffProvince/State,Country/Region,Last Update,Confirmed,Deaths,Recovered\n"
    "Hubei,Mainland China,1/23/20 17:00,444,17,28\n"
    ",South Korea,1/23/20 17:00,1,0,0\n",
    "03-01-2020.csv": "Province/State,Country/Region,Last Update,Confirmed,Deaths,Recovered,"
    "Latitude,Longitude\n"
    "Hubei,Mainland China,2020-03-01T10:13:19,66907,2761,31536,30.9756,112.2707\n"
    ",South Korea,2020-03-01T23:43:03,3736,17,30,36.0,128.0\n"
    ",Martinique,2020-03-01T23:43:03,1,0,0,14.6,-61.0\n",
    "03-02-2020.csv": "Province/State,Country/Region,Last Update,Confirmed,Deaths,Recovered,"
    "Latitude,Longitude\n"
    "Hubei,Mainland China,2020-03-02T15:03:23,67103,2803,33934,30.9756,112.2707\n"
    ",South Korea,2020-03-02T20:23:16,3700,28,30,36.0,128.0\n"
    ",South Korea,2020-03-02T20:23:16,3700,28,30,36.0,128.0\n",
    "03-03-2020.csv": "FIPS,Admin2,Province_State,Country_Region,Last_Update,Lat,Long_,Confirmed,"
    "Deaths,Recovered,Active,Combined_Key,Incident_Rate,Case_Fatality_Ratio\n"
    ',,Hubei,China,2020-03-03 23:00:00,30.9,112.2,67217,2835,36208,28174,"Hubei, China",1,4.2\n'
    ',,,Korea South,2020-03-03 23:00:00,36.0,128.0,4812,28,30,4754,"Korea South",1,0.6\n'
    ',,,"Korea, South",2020-03-03 23:00:00,36.0,128.0,abc,28,30,,"Korea, South",,\n',
}


@pytest.fixture
def reports(tmp_path):
    folder = tmp_path / "reports"
    folder.mkdir()
    for name, text in FILES.items():
        (folder / name).write_text(text, encoding="utf-8")
    return scan(folder)
