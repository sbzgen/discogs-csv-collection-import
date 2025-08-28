# discogs collection importer

<p align="center">
    <a href="https://github.com/sbzgen/discogs-csv-collection-import/blob/main/LICENSE">
        <img alt="GitHub" src="https://img.shields.io/badge/License-MIT-yellow.svg">
    </a>
    <a>
        <img alt="GitHub" src="https://img.shields.io/badge/python-3.7%2B-blue">
    </a>
</p>

## Features

- Handles rate limiting automatically
- Automatically creates missing collection folders
- Support for standard fields (`media/sleeve condition`, `rating`, `notes`)
  - **This assumes all fields are in their default position**
- Doesn't freak out when adding multiple of the same release

## Requirements

- Python >= 3.7
- pip
- [discogs_client](https://pypi.org/project/python3-discogs-client/) (too lazy to write my own rate limit handler...)

## Usage
```shell
$ import_collection_to_discogs.py -t your_api_token -c path/to/your/collection.csv
```

### cli options
* `-t` `--token`: (string) required, get your token [here](https://www.discogs.com/settings/developers)
* `-c` `--csv`: (string) path to your .csv file, defaults to `collection.csv`

## Author

[**sbzgen**](https://github.com/sbzgen)

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.