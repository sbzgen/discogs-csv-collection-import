import io
import os
import sys
import csv
import argparse
import discogs_client

from discogs_client import (
    User,
    CollectionFolder
)

from dataclasses import dataclass, field

def GetUniqueFolders(csvPath: str) -> set[str]:
    """Get all unique folder names in a .csv file."""

    folders = set()

    try:
        with io.open(csvPath, "r", encoding = "utf-8") as file:
            reader = csv.DictReader(file)

            for row in reader:
                folderName = row["CollectionFolder"].strip()

                # "Uncategorized" is the default "standard" folder.
                if not folderName or folderName == "Uncategorized":
                    continue

                folders.add(folderName)
    except FileNotFoundError:
        print(f"Error: CSV file '{csvPath}' not found")
        sys.exit(1)
    except KeyError:
        print("Error: 'CollectionFolder' column not found in CSV")
        sys.exit(1)

    return folders

@dataclass
class Release:
    id: int
    instance_id: int
    folder: str
    condition: tuple[str | None, str | None]
    notes: str = field(repr = False)
    rating: int = field(repr = False)

Releases = list[Release]

def GetReleases(csvPath: str) -> Releases:
    """Gets all releases in a .csv file."""

    releases = Releases()

    try:
        with io.open(csvPath, "r", encoding = "utf-8") as file:
            reader = csv.DictReader(file)

            for i, row in enumerate(reader, 1):
                releaseID = row["release_id"].strip()

                if not releaseID:
                    print(f"Row {i}: Missing 'release_id', skipping...")
                    continue

                mediaCondition = row["Collection Media Condition"].strip()
                sleeveCondition = row["Collection Sleeve Condition"].strip()

                if mediaCondition and mediaCondition not in discogs_client.Condition:
                    print(f"Row {i}: Has invalid media condition, skipping...")
                if sleeveCondition and sleeveCondition not in discogs_client.Condition:
                    print(f"Row {i}: Has invalid sleeve condition, skipping...")

                rating = row["Rating"].strip()

                releases.append(Release(
                    id = int(releaseID),
                    instance_id = 0,
                    folder = row["CollectionFolder"].strip(),
                    condition = (mediaCondition, sleeveCondition),
                    notes = row["Collection Notes"].strip(),
                    rating = int(rating) if rating else None
                ))
    except FileNotFoundError:
        print(f"Error: CSV file '{csvPath}' not found")
        sys.exit(1)
    except KeyError as e:
        print(f"Error: Required column {e} not found in CSV")
        sys.exit(1)

    return releases

def AddReleaseToFolder(release: Release, folder: CollectionFolder):
    """Adds an instance of a release to a folder in a collection."""

    # If we use the built-in method, we don't get the response which includes the resulting instance_id.
    folderResource = folder.fetch("resource_url")
    response = folder.client._post(f"{folderResource}/releases/{release.id}", None)

    release.instance_id = response["instance_id"]

    if release.folder != folder.name:
        release.folder = folder.name

def AddMetadataToRelease(release: Release, folder: CollectionFolder):
    """Adds metadata (condition, rating, notes) to the matching instance of a release."""

    folderResource = folder.fetch("resource_url")

    # We have to do this ourselves because discogs_client doesn't support these API methods.
    if release.condition[0]:
        # https://www.discogs.com/developers/#page:user-collection,header:user-collection-edit-fields-instance
        folder.client._post(
            f"{folderResource}/releases/{release.id}/instances/{release.instance_id}/fields/1",
            {"value": release.condition[0]},
        )
    if release.condition[1]:
        folder.client._post(
            f"{folderResource}/releases/{release.id}/instances/{release.instance_id}/fields/2",
            {"value": release.condition[1]},
        )
    if release.notes:
        folder.client._post(
            f"{folderResource}/releases/{release.id}/instances/{release.instance_id}/fields/3",
            {"value": release.notes},
        )
    if release.rating:
        # https://www.discogs.com/developers/#page:user-collection,header:user-collection-change-rating-of-release
        folder.client._post(
            f"{folderResource}/releases/{release.id}/instances/{release.instance_id}",
            {"rating": release.rating},
        )

parser = argparse.ArgumentParser(
    description = "Import collection .csv to Discogs account",
    formatter_class = argparse.RawDescriptionHelpFormatter,
    epilog = """
Example:
  import_collection_to_discogs.py -t your_api_token -c discogs-collection.csv
  import_collection_to_discogs.py --token your_api_token --csv discogs-collection.csv
"""
)

parser.add_argument("-t", "--token", required = True, help = "API token")
parser.add_argument("-c", "--csv", default = "collection.csv", help = "Path to .csv file (default: collection.csv)")

def main():
    args = parser.parse_args()

    apiToken = args.token
    csvPath = args.csv

    print("Step 1: Finding unique folders in .csv...")
    uniqueFolders = GetUniqueFolders(csvPath)

    print(uniqueFolders)

    print("Step 2: Logging onto discogs client...")
    d = discogs_client.Client("collection_importer/1.0", user_token = apiToken)
    me = d.identity()

    print("Step 3: Creating missing collection folders...")
    folders = me.collection_folders
    missingFolders = uniqueFolders - set([folder.name for folder in folders])

    if missingFolders:
        print(f"Need to create {len(missingFolders)} new folders: {sorted(missingFolders)}")
        userResource = me.fetch("resource_url")

        for folderName in missingFolders:
            me.client._post(
                f"{userResource}/collection/folders",
                {"name": folderName},
            )

        # Refresh folder lookup after creating new folders
        folders = me.collection_folders
    else:
        print("All folders already exist, no need to create any.")

    print("Step 4: Loading releases from .csv...")
    csvName = {os.path.basename(os.path.splitext(csvPath)[0])}
    releases = GetReleases(csvPath)

    if not releases:
        print(f"No valid releases found in {csvName}.")
        return

    print(f"Found {len(releases)} releases from {csvName}")

    print("Step 5: Adding releases to collection...")
    folderLUT = {folder.name: folder for folder in folders}
    releaseCount = len(releases)

    for index, release in enumerate(releases):
        try:
            folder = folderLUT[release.folder]
        except KeyError:
            folder = folders[-1]
            print(f"Folder '{release.folder}' not in collection, defaulting to 'Uncategorized'...")

        AddReleaseToFolder(release, folder)

        print(f"Release {release.id} added to collection, {releaseCount - (index + 1)} releases left to add...")

    print("Step 6: Adding metadata to each release...")

    for index, release in enumerate(releases):
        # No condition to add...
        if not release.condition and not release.notes and not release.rating:
            print(f"{release.instance_id} has no metadata, skipping...")
            continue

        folder = folderLUT.get(release.folder, folders[-1])
        AddMetadataToRelease(release, folder)

        print(f"Metadata successfully set for {release.instance_id}, {releaseCount - (index + 1)} releases left to edit...")

    print(f"Import complete.")

if __name__ == "__main__":
    main()